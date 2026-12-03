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
    mapped_datasets = Path(config.dv_data_dir) / "final_mapped"
    logger.info(f"Using {mapped_datasets} as source")
    num_dirs = sum(1 for item in mapped_datasets.iterdir() if item.is_dir())
    logger.info(f"Number of mapped resources to upload: {num_dirs}")
    correspondence = {}
    all_total_files = {}
    doi_correspondances = {}
    for directory in mapped_datasets.iterdir():
        print(f"/////////////// Starting to upload data for {directory.name} ///////////////")
        logger.info(f"/////////////// ----------------------------------- Starting to upload data for {directory.name} ///////////////")
        try:
            now = datetime.now()
            logger.info("Dataset {} started {} ".format(directory, now))
            total_files = json.loads('{}')

            # Captures DOI (Dataset identifier)
            print("DIRECTORY ", directory, " NAME ", directory.name)
            DOI = config.prefix_DOI + "/" + directory.name
            
            # Path where files are saved
            dir_path = Path(config.dv_data_dir) / "files" / directory.name

            DOI_NEW = DOI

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

                print("--- Final response after create_version is ", cv)
                correspondence = cv[1]
                cv_status = cv[0]
                first = cv[2]
                print("............ Finishing. correspondance, cv_status, first: ", correspondence, cv_status, first)
                #if cv_status == False:
                #    break
                if cv_status == False:
                    logger.error("❌ main func 1: Cannot create version for {}".format(DOI))
                    #continue
                    raise RuntimeError(f"❌ Massive error. Can't create {version.name}")
                now = datetime.now()
                logger.info("Dataset {} ended {} ".format(directory, now))
        except Exception as e:
            logger.error("❌ Error with dataset 1 {}, Error {}".format( directory, e))
        try:
            for t in total_files:
                all_total_files[t] = total_files[t]["new_id"]
        except Exception as e:
            print("❌ An exception occured! Check the logs for more info.")
            logger.error("❌ nothing all wrong", e)
    
    with open('correspondence_old_new.json', 'w') as outfile:
        json.dump(correspondence, outfile, indent=4, sort_keys=True)
    with open('all_data_files.json', 'w') as outfile:
        json.dump(all_total_files, outfile, indent=4, sort_keys=True)
    now = datetime.now()
    logger.info("Program ended {}".format(now))

if __name__ == "__main__":
    main()