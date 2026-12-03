import json
import requests
from pathlib import Path
from src.formato.biocultural_format import extract_pid_identifier
from src.utilitarios.files import read_csv, read_json
from src.utilitarios import logger
from src.config import Config

config = Config()

def load(file_metadata, version, pid, original_pid, total_files):    
    try:
        #metadata_files = (Path(config.dv_data_dir)/config.metadata_dir).glob(f"{identifier}-*.json")

        print("=== Starting file upload ===")
        if pid != original_pid:
            identifier = extract_pid_identifier(original_pid)
        else:
            identifier = extract_pid_identifier(pid)

        version_folder = Path(config.dv_data_dir) / config.files_dir / identifier 
        if not version_folder.exists():
            raise FileNotFoundError(f"The {version_folder} directory does not exists")

        version_file = f"{identifier}-{version}"
        data_file = file_metadata["dataFile"]

        # Checks if file exists
        file_path = version_folder / version_file / data_file['filename']
        if not file_path.exists():
            print(f"No existe el archivo {file_path}")
            raise FileNotFoundError(f"The file {file_path} does not exists")

        storage_id = direct_upload(pid, data_file['filesize'], file_path)
        generate_json_data(pid, file_metadata, storage_id, total_files)

        return True
    except Exception as e:
        print("❌❌❌ Massive error in file upload is ", e)

def direct_upload(pid, size, file_path):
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
                    raise RuntimeError(f"Error subiendo archivo a S3: {response.status_code} - {response.text}")
                
                etag = response.headers.get("ETag")
                if not etag:
                    raise RuntimeError(f"No se recibió ETag para la parte {part_number}")
                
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
                raise RuntimeError(f"Error subiendo archivo a S3: {response.status_code} - {response.text}")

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
        raise RuntimeError(f"Error subiendo archivo a S3: {r.status_code} - {r.text}")

    old_id = data["dataFile"]["id"]
    new_id = r.json()['data']['files'][0]['dataFile']['id']
    total_files[old_id] = {
        'new_id': new_id,
        'file': data
    }
    