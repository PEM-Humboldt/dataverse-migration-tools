from datetime import datetime
import json
from pathlib import Path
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

    logger.info("Program started {}".format(now))
    mapped_datasets = data_dir / "final_mapped"
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")
    all_total_files = {}

    doi_corr_path = data_dir / 'doi_correspondance.json'
    corr_path = data_dir / 'correspondence_old_new.json'
    all_files_path = data_dir / 'all_data_files.json'

    doi_correspondances = json.loads(doi_corr_path.read_text(encoding='utf-8')) if doi_corr_path.exists() else {}
    correspondence = json.loads(corr_path.read_text(encoding='utf-8')) if corr_path.exists() else {}
    all_total_files = json.loads(all_files_path.read_text(encoding='utf-8')) if all_files_path.exists() else {}

    batch_size = 50
    report_fields = ["original_resource", "eml_short_name", "new_doi", "status", "error_detail"]
    migration_row = None

    try:
        for idx, file in enumerate(mapped_datasets.iterdir(), start=1):
            file_name = file.name

            DOI = None
            DOI_NEW = None
            first = True
            only = True

            try:
                now = datetime.now()
                logger.info("Dataset {} started {} ".format(file, now))
                total_files = {}

                # Path where files are saved
                dir_path = data_dir / "files" / file_name

                logger.info(f"==== Starting Version creation now for {file_name}")

                with open(file, 'r', encoding='utf-8') as f:
                    file_data = json.load(f)

                # Checks if field already exists
                recurso_id = checks_if_migrated(file_data, file)
                if recurso_id in doi_correspondances:
                    logger.info(f"Omitiendo {file_name}: ya fue migrado con DOI {doi_correspondances[recurso_id]}")
                    migration_row = {
                        "original_resource": file_name,
                        "eml_short_name": recurso_id,
                        "new_doi": doi_correspondances[recurso_id],
                        "status": "SKIPPING ALREADY EXISTS",
                        "error_detail": ""
                    }

                    append_csv(migration_row, data_dir, 'migration_report.csv', report_fields)
                    continue

                cv = create_version(file_data, only, DOI, DOI_NEW, dir_path, total_files, correspondence, doi_correspondances, first, config.dv_biologico_alias)

                print("--- Final response aster create_version is ", cv)
                correspondence = cv[1]
                cv_status = cv[0]
                first = cv[2]
                doi_correspondances = cv[5]

                if cv_status == False:
                    error_msg = cv[6] if len(cv) > 6 else f"Massive error. Can't create {file_name}"
                    logger.error("❌ main func 2: Cannot create version for {}".format(file_name))
                    raise RuntimeError(error_msg)
                now = datetime.now()
                logger.info("Dataset {} ended {} ".format(file, now))

                # Guardamos el resumen de este dataset en el reporte
                migration_row = {
                    "original_resource": file_name,
                    "eml_short_name": recurso_id,
                    "new_doi": cv[4],
                    "status": "EXITOSO",
                    "error_detail": ""
                }

            except Exception as e:
                logger.error("❌ Error with dataset 1 {}, Error {}".format( file_name, e))
                migration_row = {
                    "original_resource": file_name,
                    "eml_short_name": locals().get("recurso_id", ""),
                    "new_doi": doi_correspondances.get(locals().get("recurso_id", ""), ""),
                    "status": "ERROR",
                    "error_detail": str(e)
                }
            try:
                for t in total_files:
                    all_total_files[t] = total_files[t]["new_id"]

            except Exception as e:
                print("❌ An exception occured! Check the logs for more info.")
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