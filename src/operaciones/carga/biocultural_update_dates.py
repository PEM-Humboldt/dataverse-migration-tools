import json
import sys
from pathlib import Path
import psycopg2
from psycopg2 import OperationalError, Error as PostgresError
from src.config import Config
from src.utilitarios.logger import logger

# Original from https://github.com/scholarsportal/dataverse-migration-scripts/blob/master/update_dates.py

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


def take_version(elem):
    if 'versionNumber' not in elem or elem['versionNumber'] == ':draft':
        return (sys.maxsize, sys.maxsize)
    v = int(elem['versionNumber'])
    mv = int(elem.get('versionMinorNumber', 0))
    return (v, mv)


def build_update_query(version, new_id):
    version_state = version.get('versionState')
    if version_state not in ('DRAFT', 'RELEASED'):
        return None, None

    fields = []
    params = []

    if 'lastUpdateTime' in version:
        fields.append("lastupdatetime = %s::timestamp AT TIME ZONE 'UTC'")
        params.append(version['lastUpdateTime'])

    if 'createTime' in version:
        fields.append("createtime = %s::timestamp AT TIME ZONE 'UTC'")
        params.append(version['createTime'])

    if version_state == 'RELEASED' and 'releaseTime' in version:
        fields.append("releasetime = %s::timestamp AT TIME ZONE 'UTC'")
        params.append(version['releaseTime'])

    if 'archiveTime' in version:
        fields.append("archivetime = %s::timestamp AT TIME ZONE 'UTC'")
        params.append(version['archiveTime'])

    if 'archiveNote' in version:
        fields.append("archivenote = %s")
        params.append(version['archiveNote'])

    if not fields:
        return None, None

    set_clause = ", ".join(fields)

    if version_state == 'DRAFT':
        query = f"UPDATE datasetversion SET {set_clause} WHERE dataset_id = %s AND versionstate = 'DRAFT'"
        params.append(new_id)
    else:  # RELEASED
        query = (
            f"UPDATE datasetversion SET {set_clause} "
            f"WHERE dataset_id = %s AND versionnumber = %s AND minorversionnumber = %s"
        )
        params.extend([new_id, version['versionNumber'], version['versionMinorNumber']])

    return query, params


def main():
    file_path = Path(config.dv_data_dir) / "correspondence_old_new.json"
    with open(file_path, encoding="utf-8") as f:
        datasets = json.load(f)

    connection = create_connection(
        config.db_name, config.db_user, config.db_password, config.db_host, config.db_port
    )
    if not connection:
        logger.error("Aborting: could not establish DB connection.")
        return

    try:
        for old_id, new_id in datasets.items():
            try:
                resp_old = config.api_origin.get_dataset_versions(old_id, True, False)
                if resp_old.status_code != 200:
                    logger.error(f"Origin API ERROR ({old_id}): {resp_old.text}")
                    continue

                resp_new = config.api_target.get_dataset_versions(new_id, True, False)
                if resp_new.status_code != 200:
                    logger.error(f"Target API ERROR ({new_id}): {resp_new.text}")
                    continue
            except Exception as e:
                logger.error(f"API request ERROR for {old_id} -> {new_id}: {e}")
                continue

            versions = resp_old.json().get('data', [])
            versions_new = resp_new.json().get('data', [])

            versions.sort(key=take_version)
            versions_new.sort(key=take_version)

            logger.info(f"Dataset {old_id} -> {new_id}: {len(versions)} old vs {len(versions_new)} new versions")

            if len(versions_new) != len(versions):
                logger.warning(
                    f"Skipping {old_id} -> {new_id}: version count mismatch "
                    f"(origin={len(versions)}, target={len(versions_new)})"
                )
                continue

            for version in versions:
                query, params = build_update_query(version, new_id)
                if not query:
                    continue

                try:
                    logger.info(f"Executing: {query} | params={params}")
                    execute_query(connection, query, params)
                except Exception as e:
                    logger.error(f"Failed updating version for {new_id}: {e}")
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