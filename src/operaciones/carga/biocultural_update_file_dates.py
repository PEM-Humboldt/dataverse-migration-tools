import json
from pathlib import Path
import psycopg2
from psycopg2 import OperationalError, Error as PostgresError
from src.config import Config
from src.utilitarios.logger import logger

# Original from https://github.com/scholarsportal/dataverse-migration-scripts/blob/master/update_dates_datafiles.py

config = Config()


def create_connection(db_name, db_user, db_password, db_host, db_port):
    try:
        connection = psycopg2.connect(
            database=db_name,
            user=db_user,
            password=db_password,
            host=db_host,
            port=db_port,
        )
        logger.info("Connection to PostgreSQL DB successful")
        return connection
    except OperationalError as e:
        logger.error(f"Connection ERROR: '{e}'")
        return None


def execute_query(connection, query, params=None):
    if not query:
        return
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
        connection.commit()
        logger.info("Query executed successfully")
    except PostgresError as e:
        connection.rollback()
        logger.error(f"Query ERROR: '{e}'")
        raise


def execute_read_query(connection, query, params=None):
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    except PostgresError as e:
        connection.rollback()
        logger.error(f"Read query ERROR: '{e}'")
        return None


def build_update_query(record, new_id):
    fields = []
    params = []

    if record.get('createdate') is not None:
        fields.append("createdate = %s")
        params.append(record['createdate'])

    if record.get('modificationtime') is not None:
        fields.append("modificationtime = %s")
        params.append(record['modificationtime'])

    if record.get('publicationdate') is not None:
        fields.append("publicationdate = %s")
        params.append(record['publicationdate'])

    if not fields:
        return None, None

    set_clause = ", ".join(fields)
    query = f"UPDATE dvobject SET {set_clause} WHERE id = %s AND dtype = 'DataFile'"
    params.append(new_id)
    return query, params


def main():
    datafile_dates = Path(config.dv_data_dir) / "datafile_dates.json"
    all_data_files = Path(config.dv_data_dir) / "all_data_files.json"

    with open(datafile_dates, encoding="utf-8") as fd:
        s_new = fd.read().replace("\\n", "")
        dates = json.loads(s_new)

    with open(all_data_files, encoding="utf-8") as f:
        corr = json.load(f)

    connection = create_connection(
        config.db_name, config.db_user, config.db_password, config.db_host, config.db_port
    )
    if not connection:
        logger.error("Aborting: could not establish DB connection.")
        return

    try:
        for d in dates:
            try:
                id_old = str(d['id'])
                if id_old not in corr:
                    logger.warning(f"Skipping id_old={id_old}: not found in all_data_files.json")
                    continue

                new_id = corr[id_old]

                r = execute_read_query(
                    connection,
                    "SELECT id, dtype, createdate, modificationtime, publicationdate FROM dvobject WHERE id = %s",
                    (new_id,),
                )
                if not r:
                    logger.warning(f"No dvobject found for new_id={new_id} (old_id={id_old})")
                    continue

                logger.info(f"Found {len(r)} record(s) for new_id={new_id}: {r}")

                query, params = build_update_query(d, new_id)
                if not query:
                    logger.warning(f"Skipping new_id={new_id}: no valid date fields to update")
                    continue

                logger.info(f"Executing: {query} | params={params}")
                execute_query(connection, query, params)

            except Exception as e:
                logger.error(f"Error processing record {d.get('id')}: {e}")
                if connection.closed:
                    connection = create_connection(
                        config.db_name, config.db_user, config.db_password,
                        config.db_host, config.db_port
                    )
    finally:
        if connection and not connection.closed:
            connection.close()


if __name__ == "__main__":
    main()