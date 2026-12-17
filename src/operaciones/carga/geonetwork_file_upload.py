from pathlib import Path
from src.operaciones.carga.file_upload import direct_upload_stream, generate_json_data
from src.config import Config
from src.utilitarios.files import read_json, write_csv
from src.utilitarios.logger import logger
import threading 
from concurrent.futures import ThreadPoolExecutor

config = Config()
csv_lock = threading.Lock()

def load_gn():
    reporte_rows = []
    fieldnames = ["pid", "filename", "size", "url", "estado", "detalle"]

    try:
        test_pid = 'doi:10.21068/1HUTRM'
        logger.info(f"=== Starting file upload for {test_pid}")

        gn_metadata_dir = Path(config.gn_data_dir) / config.metadata_dir
        json_files = list(gn_metadata_dir.glob("*.json"))

        if not json_files:
            logger.warning(f"No files found in {gn_metadata_dir}")
            return

        for json_path in json_files:
            data_file = read_json(Path(config.gn_data_dir) / config.metadata_dir / json_path.name)
            files_list = data_file['datasetVersion']['files']

            load_resource_files(test_pid, files_list, reporte_rows, fieldnames)

    except Exception as e:
        logger.error("An error occured while saving the files.", e)

def load_resource_files(pid, files_list, max_workers=3): #files_lis, reporte_rows, fieldnames,
    print("PID ES ===============================>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>", pid)
    print("FILES LIST ES ===============================>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>>", files_list)
    def process_single_file(file_metadata):
        filename = file_metadata['dataFile']['filename']
        size = int(file_metadata['dataFile']['filesize'])
        url = file_metadata['dataFile']['sourceUrl']

        logger.info(f"Streaming file {filename} for {pid} - FILE SIZE: {size} - URL: {url}")
        try:
            storage_id, md5_val = direct_upload_stream(pid, size, url, filename)
            total_files = []

            file_metadata['dataFile']['checksum']['value'] = md5_val

            generate_json_data(pid, file_metadata, storage_id, total_files)

            row = {
                "pid": pid,
                "filename": filename,
                "size": size,
                "url": url,
                "estado": "OK",
                "detalle": md5_val
            }

            logger.info(f"OK! file {filename} uploaded.")

        except Exception as e:
            logger.error(f"[ERROR] failed {filename} for {pid}: {e}")
            row = {
                "pid": pid,
                "filename": filename,
                "size": size,
                "url": url,
                "estado": "ERROR",
                "detalle": str(e)
            }

        # with csv_lock:
        #     reporte_rows.append(row)
        #     write_csv(reporte_rows, config.gn_data_dir, "reporte_migracion.csv", fieldnames=fieldnames)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        executor.map(process_single_file, files_list)

def main():
    load_gn()

if __name__ == '__main__':
    main()
