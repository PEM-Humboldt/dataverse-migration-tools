import sys
import time

from src.config import Config
from src.utilitarios.logger import logger

config = Config()

def get_original_id(data):
    geonetwork_reference = data['metadataBlocks'].get('externalReferences', {})
    external_fields = geonetwork_reference.get('fields', [])
    for field in external_fields:
        if field.get('typeName') == 'externalReference':
            for ref in field.get('value', []):
                other_id = ref.get('externalReferenceOtherId', {})
                if other_id.get('value'):
                    return other_id.get('value')

    return None

def check_lock(DOI_NEW):
    print("==== Starting Check lock...")
    try:
        lock = config.api_target.get_dataset_lock(DOI_NEW)
        print("LOCK Response: ", lock)
        if lock.status_code == 503:
            logger.critical("503 - Server {} is unavailable".format(config.dv_target_url))
            sys.exit()
        a = 0
        while len(lock.json()['data']) > 0 and a < 300:
            print("I'm inside the while... status is:", lock.status_code)
            logger.debug("Lock {} times {} {}".format(str(a), DOI_NEW, lock.json()))
            time.sleep(10)
            a = a + 1
            lock = config.api_target.get_dataset_lock(DOI_NEW)
            if lock.status_code == 503:
                logger.critical("503 - Server {} is unavailable".format(config.dv_target_url))
                sys.exit()
            if lock.status_code != 200:
                logger.error("❌ check_lock func: lock status {} for {}".format(lock.status_code, DOI_NEW))
                return False
    except Exception as e:
        logger.error("❌ check_lock. Error {}, dataset {} ".format(e, DOI_NEW))
        return False
    return True

