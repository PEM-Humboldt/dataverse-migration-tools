from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path
import threading
from src.operaciones.carga.common import load_state, save_report_files
from src.operaciones.carga.resources_upload import take_version, create_version
from src.config import Config
from src.utilitarios.logger import logger
from src.utilitarios.files import append_csv, append_jsonl, write_csv, write_json

config = Config()

def process_single_dataset(directory,
    data_dir,
    correspondence,
    doi_correspondances,
    all_total_files,
    data_lock):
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
        with data_lock:
            if DOI in doi_correspondances:
                logger.info(f"Omitiendo {directory.name}: ya fue migrado con DOI {doi_correspondances[DOI]}")
                return {
                    "original_doi": DOI,
                    "new_doi": DOI_NEW,
                    "versions_succeeded": versions_succeeded,
                    "versions_failed": versions_failed,
                    "migration_success": (versions_failed == 0 and versions_succeeded > 0),
                    "error_detail": "SKIPPING ALREADY EXISTS"
                }
        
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

            first = cv[2]
            cv_status = cv[0]
            DOI_NEW = cv[4]

            with data_lock:
                correspondence.update(cv[1])
                doi_correspondances.update(cv[5])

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
        return {
            "original_doi": DOI,
            "new_doi": DOI_NEW,
            "versions_succeeded": versions_succeeded,
            "versions_failed": versions_failed,
            "migration_success": (versions_failed == 0 and versions_succeeded > 0),
            "error_detail": ""
        }

    except Exception as e:
        logger.error("❌ Error with dataset 1 {}, Error {}".format( directory, e))
        return {
            "original_doi": directory,
            "new_doi": DOI_NEW if DOI_NEW else None,
            "versions_succeeded": versions_succeeded,
            "versions_failed": versions_failed,
            "migration_success": (versions_failed == 0 and versions_succeeded > 0),
            "error_detail": str(e)
        }

    finally:
        try:
            with data_lock:
                for t in total_files:
                    all_total_files[t] = total_files[t]["new_id"]
            
        except Exception as e:
            print("❌ An exception occured! Check the logs for more info.")
            logger.error("❌ An exception occured! %s", e)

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
    
    correspondence, all_total_files, doi_correspondances = load_state(data_dir)
    
    batch_size = 5
    report_fields = [
        "original_doi",
        "new_doi",
        "versions_succeeded",
        "versions_failed",
        "migration_success",
        "error_detail",
    ]

    data_lock = threading.Lock()
    
    try:
        directories = [item for item in mapped_datasets.iterdir() if item.is_dir()]

        count = 0
        max_workers = 2

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [
                executor.submit(
                    process_single_dataset,
                    directory,
                    data_dir,
                    correspondence,
                    doi_correspondances,
                    all_total_files,
                    data_lock
                ) for directory in directories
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