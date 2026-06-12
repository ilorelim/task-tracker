#!/bin/bash

set -e

BACKUP_DIR="/opt/backups/postgres"
CONTAINER_NAME="task_tracker_db"
DB_NAME="appdb"
DB_USER="appuser"
DATE=$(date + "%Y-%m-%d_%H-%M-%S")
BACKUP_FILE="$(BACKUP_DIR)/$(DB_NAME)_$(DATE).sql.gz"
LOG_FILE="/var/log/postgres_backup.log"

mkdir -p "$(BACKUP_DIR)"

echo "[$(date +"%Y-%m-%d %H:%M:%S")] Starting PostgreSQL backup..." >> "${LOG_FILE}"

if ! docker ps --format '{{.Names}}' | grep -q "^${CONTAINER_NAME}$"; then
    echo "[$(date +"%Y-%m-%d %H:%M:%S")] ERROR: Container ${CONTAINER_NAME} is not running" >> "${LOG_FILE}"
    exit 1
fi

docker exec "${CONTAINER_NAME}" pg_dump -U "${DB_USER}" "${DB_NAME}" | gzip > "${BACKUP_FILE}"

find "${BACKUP_DIR}" -type f -name "*.sql.gz" -mtime +7 -delete

echo "[$(date +"%Y-%m-%d %H:%M:%S")] Backup created: ${BACKUP_FILE}" >> "${LOG_FILE}"
echo "[$(date +"%Y-%m-%d %H:%M:%S")] Old backups older than 7 days deleted" >> "${LOG_FILE}"
