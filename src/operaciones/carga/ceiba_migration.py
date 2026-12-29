from datetime import datetime
import json
from pathlib import Path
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
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")

    correspondence, all_total_files, doi_correspondances = load_state(data_dir)
    
    batch_size = 50
    report_fields = ["original_resource", "eml_short_name", "new_doi", "status", "error_detail"]

    try:
        for idx, file in enumerate(mapped_datasets.iterdir(), start=1):
            dir_path = data_dir / "files" / file.name

            correspondence, doi_correspondances = process_file(file, dir_path, data_dir, report_fields, all_total_files, correspondence, doi_correspondances, idx, batch_size, "eml_short_name", config.dv_biologico_alias)
    finally:
        save_report_files(correspondence, all_total_files, doi_correspondances, data_dir)


    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()