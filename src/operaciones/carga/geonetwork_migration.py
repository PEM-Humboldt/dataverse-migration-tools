from datetime import datetime
import json
from pathlib import Path
from src.operaciones.carga.resources_upload import create_version
from src.config import Config
from src.utilitarios.logger import logger
from src.utilitarios.migration import get_original_id
from src.utilitarios.files import write_csv, write_json

config = Config()

def checks_if_migrated(file_data, file):
    return get_original_id(file_data.get('datasetVersion', {}))

def main():
    print("==== Starting main...")
    logger.info("==== Starting resources upload to Dataverse version 6.10.1...")
    now = datetime.now()
    logger.info("Program started {}".format(now))
    mapped_datasets = Path(config.gn_data_dir) / "raw"
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")
    all_total_files = {}

    doi_corr_path = Path(config.gn_data_dir) / 'doi_correspondance.json'
    corr_path = Path(config.gn_data_dir) / 'correspondence_old_new.json'
    doi_correspondances = json.loads(doi_corr_path.read_text(encoding='utf-8')) if doi_corr_path.exists() else {}
    correspondence = json.loads(corr_path.read_text(encoding='utf-8')) if corr_path.exists() else {}

    migration_report = []
    for file in mapped_datasets.iterdir():
        file_name = file.name
        print(file_name)
        if file_name != '183fcdcf-9f66-4c01-a7b2-627376d10be3-1.0.json':
            continue
        print(f"/////////////// Starting to upload data for {file_name} ///////////////")
        logger.info(f"/////////////// Starting to upload data for {file_name} ///////////////")
        try:
            now = datetime.now()
            logger.info("Dataset {} started {} ".format(file, now))
            total_files = json.loads('{}')

            print("DIRECTORY ", file, " NAME ", file_name)
            
            # Path where files are saved
            dir_path = Path(config.gn_data_dir) / "inventory"

            # Reads version's stored json                 
            with open(file, 'r', encoding='utf-8') as f:
                file_data = json.load(f)

            only = True
            DOI = None
            DOI_NEW = None
            first = True

            # Checks if field already exists
            recurso_id = checks_if_migrated(file_data, file)
            if recurso_id in doi_correspondances:
                logger.info(f"Omitiendo {file_name}: ya fue migrado con DOI {doi_correspondances[recurso_id]}")
                migration_report.append({
                    "original_resource": file_name,
                    "eml_short_name": recurso_id,
                    "new_doi": doi_correspondances[recurso_id],
                    "status": "SKIPPING ALREADY EXISTS",
                    "error_detail": ""
                })
                continue
            
            cv = create_version(file_data, only, DOI, DOI_NEW, dir_path, total_files, correspondence, doi_correspondances, first, config.dv_goegrafico_alias)

            print("--- Final response aster create_version is ", cv)
            correspondence = cv[1]
            cv_status = cv[0]
            first = cv[2]
            doi_correspondances = cv[5]

            write_json(correspondence, Path(config.ceiba_data_dir), 'correspondence_old_new.json')

            print("............ Finishing. correspondance, cv_status, first: ", correspondence, cv_status, first)
            if cv_status == False:
                logger.error("❌ main func 2: Cannot create version for {}".format(file.name))
                raise RuntimeError(f"Massive error. Can't create {file.name}")
            now = datetime.now()
            logger.info("Dataset {} ended {} ".format(file, now))

            migration_report.append({
                "original_resource": file_name,
                "eml_short_name": recurso_id,
                "new_doi": cv[4],
                "status": "EXITOSO",
                "error_detail": ""
            })
        except Exception as e:
            logger.error("Error with dataset 2 {}, Error {}".format( file, e))
            migration_report.append({
                "original_resource": file_name,
                "eml_short_name": locals().get("recurso_id", ""),
                "new_doi": doi_correspondances.get(locals().get("recurso_id", ""), ""),
                "status": "ERROR",
                "error_detail": str(e)
            })
        try:
            for t in total_files:
                all_total_files[t] = total_files[t]["new_id"]
        except Exception as e:
            print("An exception occured! Check the logs for more info.")
            logger.error(e)

        if migration_report:
            write_csv(migration_report, Path(config.gn_data_dir), 'migration_report.csv', migration_report[0].keys())
    write_json(all_total_files, Path(config.gn_data_dir), 'all_data_files.json')
        
    
    with open('all_data_files.json', 'w') as outfile:
        json.dump(all_total_files, outfile, indent=4, sort_keys=True)
    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()