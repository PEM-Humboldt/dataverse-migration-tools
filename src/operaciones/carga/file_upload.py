import hashlib
import json
import time
import requests
from pathlib import Path

import urllib
from src.operaciones.carga.resources_upload import check_lock
from src.formato.biocultural_format import extract_pid_identifier
from src.config import Config
from src.utilitarios.logger import logger

config = Config()

def load(file_metadata, version, pid, original_key, total_files, alias):    
    try:
        print("=== Starting file upload ===")
        print(f"Assigned PID {pid} VS original identifier {original_key}")

        match alias:
            case config.dv_socioecologico_alias:
                if pid != original_key:
                    identifier = extract_pid_identifier(original_key)
                else:
                    identifier = extract_pid_identifier(pid)
                version_folder = Path(config.dv_data_dir) / config.files_dir / identifier 
                version_file = f"{identifier}-{version}"
            case config.dv_biologico_alias:
                version_folder = Path(config.ceiba_data_dir) / config.files_dir / f"{original_key}-1.0" 
                version_file = ""

        if not version_folder.exists():
            raise FileNotFoundError(f"The {version_folder} directory does not exists")

        data_file = file_metadata["dataFile"]

        # Checks if file exists
        file_path = version_folder / version_file / data_file['filename']
        if not file_path.exists():
            print(f"No existe el archivo {file_path}")
            raise FileNotFoundError(f"The file {file_path} does not exists")

        storage_id = direct_upload(pid, data_file['filesize'], file_path)

        check_lock(pid)

        for attempt in range(3):
            try:
                generate_json_data(pid, file_metadata, storage_id, total_files)
                break
            except RuntimeError as e:
                if "400" in str(e) and attempt < 2:
                    print(f"Reintentando registro de {data_file['filename']} (intento {attempt + 2}/3)...")
                    time.sleep(3)
                    check_lock(pid)
                else:
                    raise

        return True
    except Exception as e:
        logger.exception("An error occured while uploading a file")
        print("❌❌❌ Massive error in file upload is ", e)
        raise

def encode_url(raw_url: str) -> str:
    """Codifica espacios y tildes en la URL de GeoNetwork (ej. 'Mini SAT.jpg' -> 'Mini%20SAT.jpg')."""
    parts = urllib.parse.urlsplit(raw_url)
    return urllib.parse.urlunsplit((
        parts.scheme,
        parts.netloc,
        urllib.parse.quote(parts.path),
        parts.query,
        parts.fragment,
    ))

def read_exact_bytes(stream_iter, num_bytes: int, leftover: bytearray):
    while len(leftover) < num_bytes:
        try:
            chunk = next(stream_iter)
            if chunk:
                leftover.extend(chunk)
        except StopIteration:
            break

    data = bytes(leftover[:num_bytes])
    del leftover[:num_bytes]
    return data

def request_upload_urls(pid, size):
    api_url = f"/api/datasets/:persistentId/uploadurls"
    url = config.dv_target_url + api_url

    params = {
        "persistentId": pid,
        "size": size
    }

    response = requests.get(
        url=url,
        params=params,
        headers={"X-Dataverse-key": config.dv_target_api_token},
    )

    r = response.json()
    if r.get("status") != "OK":
        raise RuntimeError(r.get("message", "Error requesting upload URLs"))

    response_data = r["data"]
    data_storage_identifier = response_data.get('storageIdentifier')

    # Collects all the URLs
    if "url" in response_data:
        urls = {"1": response_data["url"]}
    else:
        urls = response_data["urls"]


    response = {
        'urls': urls,
        'data_storage_identifier': data_storage_identifier,
        'response_data': response_data
    }
    return urls, data_storage_identifier, response_data

def direct_upload_stream(pid, size, source_url, filename=""):
    urls, data_storage_identifier, response_data = request_upload_urls(pid, size)

    md5_hash = hashlib.md5()
    safe_url = encode_url(source_url)

    with requests.get(safe_url, stream=True, timeout=120) as src_resp:
        src_resp.raise_for_status()

        # Streams file in 4mb chunks into buffer
        stream_iter = src_resp.iter_content(chunk_size=4 * 1024 * 1024)
        leftover = bytearray()

        if len(urls) > 1:
            etags = {}
            part_size = response_data["partSize"]

            total_parts = len(urls)

            logger.info(f"[{filename}] File divided in {total_parts} chunks.")
            for part_number in sorted(urls.keys(), key=int):
                s3_url = urls[part_number]

                chunk = read_exact_bytes(stream_iter, part_size, leftover)
                
                if not chunk:
                    raise RuntimeError(f"Stream failed before downloading {part_number}")

                md5_hash.update(chunk)

                s3_resp = requests.put(
                    url=s3_url,
                    data=chunk,
                    headers={"x-amz-tagging": "dv-state=temp"},
                    timeout=300,
                )

                if not s3_resp.ok:
                    raise RuntimeError(f"An error occured with {part_number} in S3: {s3_resp.status_code} - {s3_resp.text}")

                etag = s3_resp.headers.get("ETag")
                if not etag:
                    raise RuntimeError(f"No ETag was generated for {part_number}")

                etags[part_number] = etag
                logger.info(f"    OK -> Part {part_number}/{total_parts} uploaded ({len(chunk) / (1024*1024):.1f} MB)")

            comp_resp = requests.put(
                config.dv_target_url + response_data["complete"],
                json=etags,
                headers={"X-Dataverse-key": config.dv_target_api_token},
            )

            if not comp_resp.ok:
                raise RuntimeError(f"An error occured with multipart upload: {comp_resp.status_code} - {comp_resp.text}")
        else:
            logger.info(f"File being streamed in one chunk.")

            chunk = read_exact_bytes(stream_iter, size, leftover)
            md5_hash.update(chunk)

            s3_resp = requests.put(
                url=urls["1"],
                data=chunk,
                headers={"x-amz-tagging": "dv-state=temp"},
                timeout=300,
            )

            if not s3_resp.ok:
                raise RuntimeError(f"Error while uploading file to S3: {s3_resp.status_code} - {s3_resp.text}")

    return data_storage_identifier, md5_hash.hexdigest()

def direct_upload(pid, size, file_path):
    urls, data_storage_identifier, response_data = request_upload_urls(pid, size)

    if len(urls) > 1:
        etags = {}
        part_size = response_data["partSize"]

        with open(file_path, "rb") as file:
            for part_number, url in urls.items():
                chunk = file.read(part_size)
                response = requests.put(
                    url=url,
                    data=chunk,
                    headers={"x-amz-tagging": "dv-state=temp"},
                )

                if not response.ok:
                    raise RuntimeError(f"Error while uploading file to S3: {response.status_code} - {response.text}")
                
                etag = response.headers.get("ETag")
                if not etag:
                    raise RuntimeError(f"No ETag was generated for {part_number}")
                
                etags[part_number] = etag

        response = requests.put(
            config.dv_target_url + response_data["complete"],
            json=etags,
            headers={"X-Dataverse-key": config.dv_target_api_token}
        )

        if not response.ok:
            raise RuntimeError(
                f"Error completando carga multipart: "
                f"{response.status_code} - {response.text}"
            )

    else:
        with open(file_path, "rb") as file:
            response = requests.put(
                url=urls["1"],
                data=file,
                headers={"x-amz-tagging": "dv-state=temp"},
            )

            if not response.ok:
                raise RuntimeError(f"Error while uploading file to S3: {response.status_code} - {response.text}")

    return data_storage_identifier

def generate_json_data(pid, data, storage_id, total_files):
    json_data = {
        'description': data.get('description', ""),
        'categories':data.get('categories', []), 
        'restrict':data.get('restricted', False), 
        'storageIdentifier': storage_id,
        'fileName':data.get('dataFile').get('filename', ""), 
        'mimeType':data.get('dataFile').get('contentType'), 
        'checksum': {'@type': data['dataFile']['checksum']['type'], '@value': data['dataFile']['checksum']['value']}
    }

    if 'directoryLabel' in data:
        json_data['directoryLabel'] = data['directoryLabel']
    if 'provFreeform' in data:
        json_data['provFreeform'] = data['provFreeform']

    api_url = "/api/datasets/:persistentId/add"
    url = config.dv_target_url + api_url

    params = {
        "persistentId": pid
    }

    r = requests.post(
        files={
        "jsonData": (None, json.dumps(json_data))
        },
        url=url,
        params=params,
        headers={"X-Dataverse-key": config.dv_target_api_token},
    )
    if not r.ok:
        raise RuntimeError(f"Error while uploading file to S3: {r.status_code} - {r.text}")

    if data.get("dataFile").get("id"):
        old_id = data["dataFile"]["id"]
        new_id = r.json()['data']['files'][0]['dataFile']['id']
        total_files[old_id] = {
            'new_id': new_id,
            'file': data
        }
    