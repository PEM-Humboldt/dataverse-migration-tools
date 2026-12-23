import json
import psycopg2
from pathlib import Path
from psycopg2 import OperationalError
from src.config import Config
from src.utilitarios.logger import logger

# Original from https://github.com/scholarsportal/dataverse-migration-scripts/blob/master/update_dates_datafiles.py

config = Config()

def create_connection(db_name, db_user, db_password, db_host, db_port):
    connection = None
    try:
        connection = psycopg2.connect(
            database=db_name,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port,
        )
        logger.info("Connection to PostgreSQL DB successful")
    except OperationalError as e:
        logger.error(f"The ERROR '{e}' occurred")
    return connection

def execute_query(connection, query):
    cursor = connection.cursor()
    try:
        cursor.execute(query)
        logger.info("Query executed successfully")
        connection.commit()
    except OperationalError as e:
        logger.error(f"The ERROR '{e}' occurred")

def execute_read_query(connection, query):
    cursor = connection.cursor()
    result = None
    try:
        cursor.execute(query)
        result = cursor.fetchall()
        return result
    except OperationalError as e:
        logger.error(f"The ERROR '{e}' occurred")

def main():
    datafile_dates = Path(config.dv_data_dir) / "datafile_dates.json"
    all_data_files = Path(config.dv_data_dir) / "all_data_files.json"

    with open(datafile_dates) as fd:
        s = fd.read()
        s_new = s.replace("\\n", "")
        dates = json.loads(s_new)

    with open(all_data_files) as f:
        corr = json.load(f)

    connection = create_connection(config.db_name, config.db_user, config.db_password, config.db_host, config.db_port)

    for d in dates:
        try:
            id_old = d['id']

            dt = {}
            dt['createdate'] = d['createdate']
            dt['modificationtime'] = d['modificationtime']
            dt['publicationdate'] = d['publicationdate']
            new_id = corr[str(id_old)]

            createdate = d['createdate']
            modificationtime = d['modificationtime']
            publicationdate = d['publicationdate']
            r=execute_read_query(connection, "select * from dvobject where id={}".format(new_id))
            logger.info(len(r))
            for a in r:
                logger.info(r)
            if publicationdate is None:
                query = "update dvobject set createdate='{}', modificationtime='{}' where id={} and dtype='DataFile'".format(
                createdate, modificationtime, new_id)
            else:
                query = "update dvobject set publicationdate='{}', createdate='{}', modificationtime='{}' where id={} and dtype='DataFile'".format(
                    publicationdate, createdate, modificationtime, new_id)

            execute_query(connection, query)
            logger.info(query)
        except Exception as e:
            logger.error("Error {}".format(e))

    connection.close()
if __name__ == "__main__":
    main()