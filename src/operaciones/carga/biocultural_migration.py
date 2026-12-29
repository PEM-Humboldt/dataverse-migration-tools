from datetime import datetime
import json
from pathlib import Path
from src.operaciones.carga.resources_upload import take_version, create_version
from src.config import Config
from src.utilitarios.logger import logger
from src.utilitarios.files import append_csv, append_jsonl, write_csv, write_json

config = Config()

def checks_if_migrated(file_data, file):
    eml_fields = file_data.get('datasetVersion', {}).get('metadataBlocks', {}).get('biologicalMetadata', {}).get('fields', [])
    recurso_id = next((item["value"] for item in eml_fields if item.get("typeName") == "emlShortName"), file.stem)

    return recurso_id

def main():
    logger.info("==== Starting BioCultural's resources upload to Dataverse version 6.10.1...")
    now = datetime.now()
    data_dir = Path(config.dv_data_dir)

    logger.info("Program started {}".format(now))
    mapped_datasets = data_dir / "final_mapped"
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")
    
    batch_size = 5

    migration_row = None
    report_fields = [
        "original_doi",
        "new_doi",
        "versions_succeeded",
        "versions_failed",
        "migration_success",
        "error_detail",
    ]

    doi_corr_path = data_dir / 'doi_correspondance.json'
    corr_path = data_dir / 'correspondence_old_new.json'
    all_files_path = data_dir / 'all_data_files.json'

    doi_correspondances = json.loads(doi_corr_path.read_text(encoding='utf-8')) if doi_corr_path.exists() else {}
    correspondence = json.loads(corr_path.read_text(encoding='utf-8')) if corr_path.exists() else {}
    all_total_files = json.loads(all_files_path.read_text(encoding='utf-8')) if all_files_path.exists() else {}

    try:
        for idx, directory in enumerate(mapped_datasets.iterdir(), start=1):
            print(f"/////////////// ----------------------------------- Starting to upload {directory.name} resource ----------------------------------- ///////////////")
            logger.info(f"/////////////// ----------------------------------- Starting to upload {directory.name} resource ----------------------------------- ///////////////")

            DOI = config.prefix_DOI + "/" + directory.name
            DOI_NEW = DOI
            versions_succeeded = 0
            versions_failed = 0

            try:
                now = datetime.now()
                logger.info("Dataset {} started {} ".format(directory, now))
                total_files = {}

                # Captures DOI (Dataset identifier)

                if DOI in doi_correspondances:
                    logger.info(f"Omitiendo {directory.name}: ya fue migrado con DOI {doi_correspondances[DOI]}")
                    migration_row = {
                        "original_doi": DOI,
                        "new_doi": DOI_NEW,
                        "versions_succeeded": versions_succeeded,
                        "versions_failed": versions_failed,
                        "migration_success": (versions_failed == 0 and versions_succeeded > 0),
                        "error_detail": "SKIPPING ALREADY EXISTS"
                    }
                    append_csv(migration_row, data_dir, 'migration_report.csv', report_fields)

                    continue
                
                # Path where files are saved
                dir_path = data_dir / "files" / directory.name

                sorted_versions = sorted(
                    [f for f in directory.iterdir() if f.is_file()],
                    key=lambda f: take_version(f.stem)
                )

                if len(sorted_versions) == 1:
                    only = True
                else:
                    only = False

                first = True
                for version in sorted_versions:
                    print(f" ----- Working with {version.name} version -------- ")
                    logger.info(f" ----- Working with {version.name} version -------- ")
                    """ ⚠️⚠️⚠️⚠️⚠️⚠️ ¡¡¡¡¡¡¡¡¡¡¡MUCHO CUIDADO!!!!!!! ¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡¡WARNING EXTREMO!!!!!!!!!!!!!!!!!!!!!!!!!!!!! ⚠️⚠️⚠️⚠️⚠️⚠️⚠️
                    Las siguientes lineas comentadas destruirán el dataset en el origen. Este paso será necesario para poder publicar a Crossref los nuevos
                    recursos en la instancia final. Esto sólo debe probarse apuntando a un ambiente de origen LOCAL y controlado, de lo contrario podría ocasionar
                    pérdidas de información en producción. ¡MUCHA PRECAUCIÓN!"""

                    #logger.info("Here the dataset should be destroyed but i wont do that for now.")
                    #resp = config.dv_origin_url.destroy_dataset(DOI)
                    #if resp.status_code != 200:
                    #     logger.warning("main func: Cannot destroy dataset {}, status {} ".format(DOI, resp.status_code))
                    """ ----------- ⚠️⚠️⚠️⚠️⚠️⚠️ ----------- """

                    # Reads version's stored json                 
                    with open(version, 'r', encoding='utf-8') as file:
                        version_data = json.load(file)

                    logger.info(f"==== Starting Version creation now for {DOI}")

                    cv = create_version(version_data, only, DOI, DOI_NEW, dir_path, total_files, correspondence, doi_correspondances, first, config.dv_socioecologico_alias)

                    if cv is None:
                        versions_failed += 1
                        logger.error(f"❌ main func: create_version returned None for {DOI}")
                        raise RuntimeError(f"❌ Massive error. Can't create {version.name}")

                    correspondence = cv[1]
                    cv_status = cv[0]
                    first = cv[2]
                    doi_correspondances = cv[5]
                    DOI_NEW = cv[4]

                    if cv_status:
                        versions_succeeded += 1
                    else:
                        versions_failed += 1
                    if cv_status == False:
                        logger.error("❌ main func 1: Cannot create version for {}".format(DOI))
                        raise RuntimeError(f"❌ Massive error. Can't create {version.name}")
                    now = datetime.now()
                    logger.info("Dataset {} ended {} ".format(directory, now))
                    
                # Checks if it failed half-way
                total_expected = len(sorted_versions)
                if (versions_succeeded + versions_failed) < total_expected:
                    versions_failed = total_expected - versions_succeeded

                # Guardamos el resumen de este dataset en el reporte
                migration_row = {
                    "original_doi": DOI,
                    "new_doi": DOI_NEW,
                    "versions_succeeded": versions_succeeded,
                    "versions_failed": versions_failed,
                    "migration_success": (versions_failed == 0 and versions_succeeded > 0),
                    "error_detail": ""
                }

            except Exception as e:
                logger.error("❌ Error with dataset 1 {}, Error {}".format( directory, e))
                migration_row = {
                    "original_doi": directory,
                    "new_doi": DOI_NEW if DOI_NEW else None,
                    "versions_succeeded": versions_succeeded,
                    "versions_failed": versions_failed,
                    "migration_success": (versions_failed == 0 and versions_succeeded > 0),
                    "error_detail": str(e)
                }

            finally:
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