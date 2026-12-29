from datetime import datetime
from pathlib import Path

from src.config import Config
from src.utilitarios.logger import logger
from src.utilitarios.migration import get_original_id
from src.operaciones.carga.common import load_state, process_file, save_report_files

config = Config()

def checks_if_migrated(file_data, file):
    return get_original_id(file_data.get('datasetVersion', {}))

def main():
    print("==== Starting main...")
    logger.info("==== Starting resources upload to Dataverse version 6.10.1...")
    now = datetime.now()

    data_dir = Path(config.gn_data_dir)

    mapped_datasets = data_dir / "raw"

    logger.info("Program started {}".format(now))
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")

    correspondence, all_total_files, doi_correspondances = load_state(data_dir)

    batch_size = 50
    report_fields = [ "original_resource",
        "original_id",
        "new_doi",
        "status",
        "error_detail"]
    
    try:
        for idx, file in enumerate(mapped_datasets.iterdir(), start=1):
            dir_path = data_dir / "inventory"
            correspondence, doi_correspondances = process_file(file, dir_path, data_dir, report_fields, all_total_files, correspondence, doi_correspondances, idx, batch_size, "original_id", config.dv_goegrafico_alias)

    finally:
        save_report_files(correspondence, all_total_files, doi_correspondances, data_dir)

    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()