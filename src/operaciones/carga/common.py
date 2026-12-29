from datetime import datetime
import json
from pathlib import Path

from src.operaciones.carga.resources_upload import create_version
from src.operaciones.carga.biocultural_migration import checks_if_migrated
from src.utilitarios.files import append_csv, write_json
from src.utilitarios.logger import logger

def process_file(file, dir_path, data_dir, report_fields, all_total_files, correspondence, doi_correspondances, idx, batch_size, column_name, alias):
    file_name = file.name

    DOI = None
    DOI_NEW = None
    first = True
    only = True

    migration_row = None

    logger.info(f"/////////////// Starting to upload data for {file_name} ///////////////")
    try:
        now = datetime.now()
        logger.info("Dataset {} started {} ".format(file, now))
        total_files = {}

        logger.info(f"==== Starting Version creation now for {file_name}")

        with open(file, 'r', encoding='utf-8') as f:
            file_data = json.load(f)

        # Checks if field already exists
        recurso_id = checks_if_migrated(file_data, file)
        if recurso_id in doi_correspondances:
            logger.info(f"Omitiendo {file_name}: ya fue migrado con DOI {doi_correspondances[recurso_id]}")
            migration_row = {
                "original_resource": file_name,
                column_name: recurso_id,
                "new_doi": doi_correspondances[recurso_id],
                "status": "SKIPPING ALREADY EXISTS",
                "error_detail": ""
            }

            return correspondence, doi_correspondances

        cv = create_version(file_data, only, DOI, DOI_NEW, dir_path, total_files, correspondence, doi_correspondances, first, alias)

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

        migration_row = {
            "original_resource": file_name,
            column_name: recurso_id,
            "new_doi": cv[4],
            "status": "EXITOSO",
            "error_detail": ""
        }

    except Exception as e:
        logger.error("❌ Exception raised, error with dataset {}, Error {}".format( file_name, e))
        migration_row = {
            "original_resource": file_name,
            column_name: locals().get("recurso_id", ""),
            "new_doi": doi_correspondances.get(locals().get("recurso_id", ""), ""),
            "status": "ERROR",
            "error_detail": str(e)
        }

    finally:
        save_progress(total_files, all_total_files, migration_row, data_dir, report_fields, idx, batch_size, correspondence, doi_correspondances)
    
    return correspondence, doi_correspondances

def save_progress(total_files, all_total_files, migration_row, data_dir, report_fields, idx, batch_size, correspondence, doi_correspondances):
    try:
        for t in total_files:
            all_total_files[t] = total_files[t]["new_id"]
        
    except Exception as e:
        print("❌ An exception occured! Check the logs for more info.")
        logger.error("❌ An exception occured! %s", e)

    append_csv(migration_row, data_dir, 'migration_report.csv', report_fields)

    if idx % batch_size == 0:
        save_report_files(correspondence, all_total_files, doi_correspondances, data_dir)

def save_report_files(correspondence, all_total_files, doi_correspondances, data_dir):
    write_json(correspondence, data_dir, 'correspondence_old_new.json')
    write_json(all_total_files, data_dir, 'all_data_files.json')
    write_json(doi_correspondances, data_dir, 'doi_correspondance.json')

def load_state(data_dir: Path, load_doi_corr: bool = True):
    def _load(filename: str) -> dict:
        path = data_dir / filename
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    correspondence = _load("correspondence_old_new.json")
    all_total_files = _load("all_data_files.json")
    doi_correspondances = _load("doi_correspondance.json") if load_doi_corr else {}
    return correspondence, all_total_files, doi_correspondances