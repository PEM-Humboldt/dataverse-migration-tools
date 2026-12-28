from datetime import datetime
import json
from pathlib import Path
from src.operaciones.carga.resources_upload import create_version
from src.config import Config
from src.utilitarios.logger import logger
from src.utilitarios.migration import get_original_id
from src.utilitarios.files import append_csv, write_csv, write_json

config = Config()

def checks_if_migrated(file_data, file):
    return get_original_id(file_data.get('datasetVersion', {}))

def main():
    print("==== Starting main...")
    logger.info("==== Starting resources upload to Dataverse version 6.10.1...")
    data_dir = Path(config.gn_data_dir)

    now = datetime.now()
    logger.info("Program started {}".format(now))
    mapped_datasets = data_dir / "raw"
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")

    batch_size = 50
    migration_row = None
    report_fields = [
        "original_resource",
        "original_id",
        "new_doi",
        "status",
        "error_detail"
    ]

    doi_corr_path = data_dir / 'doi_correspondance.json'
    corr_path = data_dir / 'correspondence_old_new.json'
    all_files_path = data_dir / 'all_data_files.json'

    doi_correspondances = json.loads(doi_corr_path.read_text(encoding='utf-8')) if doi_corr_path.exists() else {}
    correspondence = json.loads(corr_path.read_text(encoding='utf-8')) if corr_path.exists() else {}
    all_total_files = json.loads(all_files_path.read_text(encoding='utf-8')) if all_files_path.exists() else {}

    try:
        for idx, file in enumerate(mapped_datasets.iterdir(), start=1):
            file_name = file.name

            only = True
            DOI = None
            DOI_NEW = None
            first = True

            logger.info(f"/////////////// Starting to upload data for {file_name} ///////////////")
            try:
                now = datetime.now()
                logger.info("Dataset {} started {} ".format(file, now))
                total_files = {}
                
                # Path where files are saved
                dir_path = data_dir / "inventory"

                # Reads version's stored json                 
                with open(file, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)

                # Checks if field already exists
                recurso_id = checks_if_migrated(file_data, file)
                if recurso_id in doi_correspondances:
                    logger.info(f"Omitiendo {file_name}: ya fue migrado con DOI {doi_correspondances[recurso_id]}")
                    migration_row = {
                        "original_resource": file_name,
                        "original_id": recurso_id,
                        "new_doi": doi_correspondances[recurso_id],
                        "status": "SKIPPING ALREADY EXISTS",
                        "error_detail": ""
                    }

                    append_csv(migration_row, data_dir, 'migration_report.csv', report_fields)

                    continue
                
                cv = create_version(file_data, only, DOI, DOI_NEW, dir_path, total_files, correspondence, doi_correspondances, first, config.dv_goegrafico_alias)

                correspondence = cv[1]
                cv_status = cv[0]
                first = cv[2]
                doi_correspondances = cv[5]

                if cv_status == False:
                    logger.error("❌ main func 2: Cannot create version for {}".format(file.name))
                    raise RuntimeError(f"Massive error. Can't create {file.name}")
                now = datetime.now()
                logger.info("Dataset {} ended {} ".format(file, now))

                migration_row = {
                    "original_resource": file_name,
                    "original_id": recurso_id,
                    "new_doi": cv[4],
                    "status": "EXITOSO",
                    "error_detail": ""
                }
            except Exception as e:
                logger.error("Error with dataset 2 {}, Error {}".format( file, e))
                migration_row = {
                    "original_resource": file_name,
                    "original_id": locals().get("recurso_id", ""),
                    "new_doi": doi_correspondances.get(locals().get("recurso_id", ""), ""),
                    "status": "ERROR",
                    "error_detail": str(e)
                }
            try:
                for t in total_files:
                    all_total_files[t] = total_files[t]["new_id"]
            except Exception as e:
                print("An exception occured! Check the logs for more info.")
                logger.error("❌ An exception occured! %s", e)

            append_csv(migration_row, data_dir, 'migration_report.csv', report_fields)

            if idx % batch_size == 0:
                write_json(correspondence, data_dir, 'correspondence_old_new.json')
                write_json(all_total_files, data_dir, 'all_data_files.json')
                write_json(doi_correspondances, data_dir, 'doi_correspondance.json')

    finally:
        write_json(correspondence, data_dir, 'correspondence_old_new.json')
        write_json(all_total_files, data_dir, 'all_data_files.json')
        write_json(doi_correspondances, data_dir, 'doi_correspondance.json')

    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()