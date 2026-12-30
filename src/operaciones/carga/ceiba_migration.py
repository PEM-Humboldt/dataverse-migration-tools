from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path
import threading
from src.operaciones.carga.common import load_state, process_file, save_report_files
from src.operaciones.carga.resources_upload import take_version, create_version
from src.config import Config
from src.utilitarios.logger import logger
from src.utilitarios.files import append_csv, write_csv, write_json

config = Config()

def checks_if_migrated(file_data, file):
    eml_fields = file_data.get('datasetVersion', {}).get('metadataBlocks', {}).get('biologicalMetadata', {}).get('fields', [])
    recurso_id = next((item["value"] for item in eml_fields if item.get("typeName") == "emlShortName"), file.stem)

    return recurso_id

def main():
    logger.info("==== Starting Ceiba's resources upload to Dataverse version 6.10.1...")
    now = datetime.now()

    data_dir = Path(config.ceiba_data_dir)

    mapped_datasets = data_dir / "final_mapped"

    logger.info("Program started {}".format(now))
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")

    correspondence, all_total_files, doi_correspondances = load_state(data_dir)
    
    batch_size = 50
    report_fields = ["original_resource", 
        "eml_short_name", 
        "new_doi", 
        "status", 
        "error_detail"]
    data_lock = threading.Lock()

    try:
        files = [item for item in mapped_datasets.iterdir() if item.is_file()]

        count = 0
        max_workers = 2

        dir_path = data_dir / "inventory"
        with ThreadPoolExecutor(max_workers = max_workers) as executor:
            futures = [
                executor.submit(
                    process_file,
                    file, 
                    dir_path, 
                    all_total_files, 
                    correspondence, 
                    doi_correspondances,
                    "eml_short_name", 
                    config.dv_biologico_alias,
                    data_lock
                ) for file in files
            ]

            for future in as_completed(futures):
                migration_row = future.result()
                count += 1

                append_csv(migration_row, data_dir, 'migration_report.csv', report_fields)
                
                if count % batch_size == 0:
                    with data_lock:
                        save_report_files(correspondence, all_total_files, doi_correspondances, data_dir)
                        
    finally:
        with data_lock:
            save_report_files(correspondence, all_total_files, doi_correspondances, data_dir)

    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()