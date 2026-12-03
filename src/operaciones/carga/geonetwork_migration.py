from datetime import datetime
import json
from pathlib import Path
from src.operaciones.carga.resources_upload import take_version, create_version
from src.config import Config
from src.utilitarios.logger import logger

config = Config()

def main():
    print("==== Starting main...")
    logger.info("==== Starting resources upload to Dataverse version 6.10.1...")
    now = datetime.now()
    logger.info("Program started {}".format(now))
    mapped_datasets = Path(config.gn_data_dir) / "raw"
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")
    correspondence = {}
    all_total_files = {}
    for file in mapped_datasets.iterdir():
        print(f"/////////////// Starting to upload data for {file.name} ///////////////")
        logger.info(f"/////////////// Starting to upload data for {file.name} ///////////////")
        try:
            now = datetime.now()
            logger.info("Dataset {} started {} ".format(file, now))
            total_files = json.loads('{}')

            # Captures DOI (Dataset identifier)
            print("DIRECTORY ", file, " NAME ", file.name)
            #DOI = config.prefix_DOI + "/" + file.name
            
            # Path where files are saved
            dir_path = Path(config.gn_data_dir) / "inventory"

            #DOI_NEW = DOI

            # Reads version's stored json                 
            with open(file, 'r', encoding='utf-8') as file:
                file_data = json.load(file)

            only = True
            DOI = None
            DOI_NEW = None
            first = True
            cv = create_version(file_data, only, DOI, DOI_NEW, dir_path, total_files, correspondence, first, config.dv_goegrafico_alias)

            print("--- Final response aster create_version is ", cv)
            correspondence = cv[1]
            cv_status = cv[0]
            first = cv[2]
            print("............ Finishing. correspondance, cv_status, first: ", correspondence, cv_status, first)
            #if cv_status == False:
            #    break
            if cv_status == False:
                logger.error("❌ main func 2: Cannot create version for {}".format(file.name))
                #continue
                raise RuntimeError(f"Massive error. Can't create {file.name}")
            now = datetime.now()
            logger.info("Dataset {} ended {} ".format(file, now))
        except Exception as e:
            logger.error("Error with dataset 2 {}, Error {}".format( file, e))
        try:
            for t in total_files:
                all_total_files[t] = total_files[t]["new_id"]
        except Exception as e:
            print("An exception occured! Check the logs for more info.")
            logger.error(e)
    
    with open('correspondence_old_new.json', 'w') as outfile:
        json.dump(correspondence, outfile, indent=4, sort_keys=True)
    with open('all_data_files.json', 'w') as outfile:
        json.dump(all_total_files, outfile, indent=4, sort_keys=True)
    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()