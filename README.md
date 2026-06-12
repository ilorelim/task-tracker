# Task Tracker Deployment Documentation

## 1. Описание проекта

Данный проект представляет собой учебный пример автоматизированного развертывания веб-приложения и базы данных PostgreSQL на виртуальной машине.

В проекте используется веб-приложение на Python FastAPI. Приложение работает с базой данных PostgreSQL и предоставляет REST API для создания, просмотра и удаления задач.

Основная цель проекта — показать полный процесс развертывания приложения через Infrastructure as Code подход:

* приложение контейнеризируется через Dockerfile;
* приложение и база данных запускаются через Docker Compose;
* виртуальная машина настраивается автоматически через Ansible;
* создается отдельный пользователь для деплоя;
* настраиваются права на файлы проекта;
* PostgreSQL сохраняет данные в Docker volume;
* резервное копирование базы выполняется Bash-скриптом;
* backup-скрипт автоматически добавляется в cron через Ansible.

---

## 2. Общая архитектура

Проект состоит из трех основных уровней:

1. Машина разработчика.
2. Виртуальная машина Ubuntu.
3. Docker Compose stack внутри виртуальной машины.

Схема:

```text
Developer machine
       |
       | SSH / Ansible
       v
Ubuntu Virtual Machine
       |
       | Docker Compose
       v
+----------------------+        +----------------------+
| task_tracker_app     | -----> | task_tracker_db      |
| FastAPI application  |        | PostgreSQL database  |
| port 8000            |        | port 5432            |
+----------------------+        +----------------------+
                                           |
                                           v
                                  postgres_data volume
```

Разработчик запускает Ansible playbook со своей основной машины. Ansible подключается к виртуальной машине по SSH, устанавливает необходимые пакеты, копирует проект и запускает Docker Compose stack.

---

## 3. Архитектура контейнеров

В проекте используется два контейнера:

```text
task_tracker_app — контейнер с FastAPI-приложением
task_tracker_db  — контейнер с PostgreSQL
```

Приложение подключается к базе данных через внутреннюю Docker Compose сеть.

В `docker-compose.yml` приложение получает переменные окружения:

```yaml
DB_HOST: db
DB_PORT: 5432
DB_NAME: appdb
DB_USER: appuser
DB_PASSWORD: apppassword
```

Значение:

```text
DB_HOST=db
```

означает, что приложение подключается к сервису PostgreSQL по имени сервиса `db` внутри Docker Compose сети.

PostgreSQL создается с помощью официального Docker-образа:

```yaml
image: postgres:16
```

Для инициализации базы используются переменные:

```yaml
POSTGRES_DB: appdb
POSTGRES_USER: appuser
POSTGRES_PASSWORD: apppassword
```

---

## 4. Хранение данных PostgreSQL

Данные PostgreSQL сохраняются в Docker named volume:

```yaml
volumes:
  - postgres_data:/var/lib/postgresql/data
```

Volume объявлен в конце `docker-compose.yml`:

```yaml
volumes:
  postgres_data:
```

Это нужно для того, чтобы данные базы не удалялись при остановке или пересоздании контейнера PostgreSQL.

---

## 5. Healthcheck PostgreSQL

Для PostgreSQL настроен healthcheck:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
  interval: 10s
  timeout: 5s
  retries: 5
  start_period: 10s
```

Команда:

```bash
pg_isready -U appuser -d appdb
```

проверяет, готов ли PostgreSQL принимать подключения к базе `appdb` от пользователя `appuser`.

Приложение зависит от состояния базы данных:

```yaml
depends_on:
  db:
    condition: service_healthy
```

Это значит, что контейнер приложения будет запущен только после того, как контейнер PostgreSQL перейдет в состояние `healthy`.

---

## 6. Структура проекта

```text
innowise-assestment/
├── app/
│   ├── Dockerfile
│   ├── main.py
│   └── requirements.txt
│
├── ansible/
│   ├── ansible.cfg
│   ├── inventory.ini
│   └── playbook.yml
│
├── scripts/
│   └── backup_sql.sh
│
├── docker-compose.yml
└── README.md
```

Описание файлов:

| Файл                         | Назначение                                        |
| ---------------------------- | ------------------------------------------------- |
| `app/Dockerfile`             | Dockerfile для сборки образа FastAPI-приложения   |
| `app/main.py`                | Код Python FastAPI-приложения                     |
| `app/requirements.txt`       | Python-зависимости                                |
| `docker-compose.yml`         | Описание контейнеров приложения и PostgreSQL      |
| `ansible/inventory.ini`      | Описание виртуальной машины для Ansible           |
| `ansible/ansible.cfg`        | Настройки Ansible                                 |
| `ansible/playbook.yml`       | Playbook для настройки ВМ и деплоя проекта        |
| `scripts/backup_sql.sh` | Bash-скрипт для резервного копирования PostgreSQL |
| `README.md`                  | Документация проекта                              |

---

## 7. Требования перед запуском

На основной машине разработчика должны быть установлены:

* SSH client;
* Ansible;
* доступ по SSH к виртуальной машине.

Проверить Ansible:

```bash
ansible --version
```

Проверить SSH-подключение к виртуальной машине:

```bash
ssh ubuntu@IP_VM
```

Пример:

```bash
ssh ubuntu@10.59.77.120
```

---

## 8. Настройка inventory

Файл inventory находится по пути:

```text
ansible/inventory.ini
```

Содержимое файла:

```ini
[app_servers]
ansible-vm ansible_host=10.73.247.10 ansible_user=ubuntu
```

Где:

```text
app_servers — группа серверов
ansible-vm — имя сервера внутри Ansible
ansible_host — IP-адрес виртуальной машины
ansible_user — пользователь для SSH-подключения
```

Перед запуском playbook необходимо заменить IP-адрес на IP своей виртуальной машины.

---

## 9. Настройка ansible.cfg

Файл настроек Ansible находится по пути:

```text
ansible/ansible.cfg
```

Содержимое файла:

```ini
[defaults]
inventory = inventory.ini
host_key_checking = False
retry_files_enabled = False 
```

```
invevtory.ini - Файл содержащий удаленную ВМ
host_key_checking = False - обеспечивает вход по SSH без подтверждения
retry_files_enabled = False - отключает создание .retry файлов содержищие список хостов при возникновении ошибки при запуске playbook
```

Этот файл позволяет запускать Ansible-команды без постоянного указания inventory через `-i inventory.ini`.

---

## 10. Проверка подключения Ansible

Перед запуском playbook нужно проверить, что Ansible может подключиться к виртуальной машине.

Перейти в папку Ansible:

```bash
cd ansible
```

Выполнить проверку:

```bash
ansible app_servers -m ping
```

Ожидаемый результат:

```text
ansible-vm | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
```

Если получен ответ `pong`, значит Ansible успешно подключается к виртуальной машине по SSH.

---

## 11. Запуск Ansible playbook

Для автоматической настройки виртуальной машины и деплоя проекта используется файл:

```text
ansible/playbook.yml
```

Запуск playbook:

```bash
cd ansible
ansible-playbook playbook.yml
```

После запуска Ansible выполнит настройку сервера и развернет Docker Compose stack.

---

## 12. Что делает playbook

Ansible playbook выполняет следующие действия:

1. Подключается к виртуальной машине по SSH.
2. Обновляет apt cache.
3. Обновляет системные пакеты.
4. Устанавливает необходимые пакеты:

   * `docker.io`;
   * `docker-compose-v2`;
   * `python3`;
   * `python3-pip`;
   * `curl`.
5. Запускает и включает Docker service.
6. Создает группу `deploy`.
7. Создает пользователя `deploy`.
8. Добавляет пользователя `deploy` в группу `docker`.
9. Создает директорию проекта:

```text
/opt/task-tracker
```

10. Создает директорию приложения:

```text
/opt/task-tracker/app
```

11. Копирует `docker-compose.yml` на виртуальную машину.
12. Копирует файлы приложения:

* `Dockerfile`;
* `main.py`;
* `requirements.txt`.

13. Назначает владельца файлов и директорий:

```text
deploy:deploy
```

14. Настраивает права на файлы и директории.
15. Создает директорию для backup-файлов:

```text
/opt/backups/postgres
```

16. Копирует backup-скрипт:

```text
/opt/task-tracker/backup_postgres.sh
```

17. Добавляет cron-задачу для ежедневного backup PostgreSQL.
18. Запускает Docker Compose stack командой:

```bash
docker compose up -d --build
```

---

## 13. Пользователь и права

Для проекта создается отдельный пользователь:

```text
deploy
```

Он используется как владелец файлов приложения.

Директория проекта:

```text
/opt/task-tracker
```

Владелец:

```text
deploy:deploy
```

Права директорий:

```text
0755
```

Права файлов:

```text
0644
```

Backup-скрипт принадлежит пользователю `root` и имеет права:

```text
0755
```

Проверить права можно командами:

```bash
ls -la /opt/task-tracker
ls -la /opt/task-tracker/app
```

Пример результата:

```text
-rw-r--r-- deploy deploy docker-compose.yml
drwxr-xr-x deploy deploy app
-rwxr-xr-x root   root   backup_postgres.sh
```

---

## 14. Проверка статуса после деплоя

После завершения playbook нужно подключиться к виртуальной машине:

```bash
ssh ubuntu@IP_VM
```

Перейти в директорию проекта:

```bash
cd /opt/task-tracker
```

Проверить контейнеры:

```bash
sudo docker compose ps
```

Ожидается, что будут запущены два контейнера:

```text
task_tracker_app
task_tracker_db
```

Контейнер PostgreSQL должен быть в состоянии `healthy`.

---

## 15. Проверка Docker Volumes

Проверить Docker volumes:

```bash
sudo docker volume ls
```

---

## 16. Проверка приложения внутри ВМ

Проверить health endpoint приложения:

```bash
curl http://localhost:8080/health
```

Ожидаемый ответ:

```json
{"status":"ok"}
```

Проверить подключение приложения к PostgreSQL:

```bash
curl http://localhost:8000/db-health
```

Ожидаемый ответ:

```json
{"database":"ok","result":1}
```

---

## 17. Проверка приложения с основной машины

С основной машины приложение можно проверить по IP виртуальной машины:

```bash
curl http://IP_VM:8080/health
```

Пример:

```bash
curl http://10.73.247.10:8080/health
```

Ожидаемый ответ:

```json
{"status":"ok"}
```

Если приложение работает внутри ВМ, но не открывается с основной машины, нужно проверить:

* правильность IP-адреса ВМ;
* доступность порта `8080`;
* firewall;
* proxy-настройки браузера или системы.

---

## 18. Проверка логов контейнеров

Проверить логи приложения:

```bash
cd /opt/task-tracker
sudo docker compose logs app
```

Проверить логи PostgreSQL:

```bash
sudo docker compose logs db
```

Проверить последние строки логов:

```bash
sudo docker compose logs --tail=50 app
sudo docker compose logs --tail=50 db
```

---

## 19. Проверка API приложения

Создать задачу:

```bash
curl -X POST http://localhost:8080/tasks \
  -H "Content-Type: application/json" \
  -d '{"title": "Test task", "description": "Created after deployment"}'
```

Получить список задач:

```bash
curl http://localhost:8080/tasks
```

Удалить задачу:

```bash
curl -X DELETE http://localhost:8080/tasks/1
```
```
Команды в таком виде должны запускаться из ВМ, если эти команды выполнять с хоста надо заменить localhost на IP вашей ВМ
```
---

## 20. Резервное копирование PostgreSQL

Backup PostgreSQL выполняется скриптом:

```text
/opt/task-tracker/backup_postgres.sh
```

Скрипт делает следующее:

1. Создает директорию для backup, если она отсутствует.
2. Проверяет, что контейнер PostgreSQL запущен.
3. Выполняет `pg_dump` базы данных `appdb` из контейнера `task_tracker_db`.
4. Архивирует дамп через `gzip`.
5. Сохраняет архив в директорию backup.
6. Удаляет backup-файлы старше 7 дней.
7. Записывает информацию о выполнении в лог.

---

## 21. Где лежат backup-файлы

Backup-файлы PostgreSQL хранятся на виртуальной машине в директории:

```text
/opt/backups/postgres
```

Проверить список backup-файлов:

```bash
ls -altr /opt/backups/postgres
```

Пример имени backup-файла:

```text
appdb_2026-06-11_03-00-00.sql.gz
```

Формат имени:

```text
appdb_ГОД-МЕСЯЦ-ДЕНЬ_ЧАС-МИНУТА-СЕКУНДА.sql.gz
```

---

## 22. Где лежит backup-скрипт

Backup-скрипт находится здесь:

```text
/opt/task-tracker/backup_postgres.sh
```

Проверить файл:

```bash
ls -la /opt/task-tracker/backup_postgres.sh
```

Ожидаемые права:

```text
-rwxr-xr-x root root backup_postgres.sh
```

---

## 23. Где лежит лог backup

Лог backup-скрипта находится здесь:

```text
/var/log/postgres_backup.log
```

Посмотреть лог:

```bash
sudo cat /var/log/postgres_backup.log
```

Посмотреть последние строки лога:

```bash
sudo tail -n 20 /var/log/postgres_backup.log
```

---

## 24. Cron-задача backup

Cron-задача добавляется автоматически через Ansible playbook.

Проверить cron root-пользователя:

```bash
sudo crontab -l
```

Ожидаемая запись:

```cron
#Ansible: PostgreSQL daily backup
0 3 * * * /opt/task-tracker/backup_postgres.sh
```

Это означает, что backup запускается каждый день в 03:00.

---

## 25. Проверка backup вручную

Чтобы не ждать автоматического запуска cron, backup можно запустить вручную:

```bash
sudo /opt/task-tracker/backup_postgres.sh
```

После этого проверить директорию backup:

```bash
ls -lh /opt/backups/postgres
```

Проверить лог:

```bash
sudo cat /var/log/postgres_backup.log
```

Проверить содержимое архива:

```bash
gzip -dc /opt/backups/postgres/ИМЯ_BACKUP_ФАЙЛА.sql.gz | head
```

Если backup создан корректно, в выводе будут строки SQL dump PostgreSQL.

---

## 26. Удаление старых backup

Скрипт автоматически удаляет backup-файлы старше 7 дней командой:

```bash
find /opt/backups/postgres -type f -name "*.sql.gz" -mtime +7 -delete
```

Это предотвращает бесконечный рост директории с резервными копиями.

---

## 27. Остановка проекта

Остановить контейнеры на виртуальной машине:

```bash
cd /opt/task-tracker
sudo docker compose down
```

Эта команда удаляет контейнеры, но оставляет volume PostgreSQL.

Остановить контейнеры и удалить volume:

```bash
sudo docker compose down -v
```

Важно: команда с флагом `-v` удалит данные PostgreSQL volume.

---

## 28. Повторный деплой

Для повторного деплоя нужно изменить файлы проекта на основной машине и заново запустить playbook:

```bash
cd ansible
ansible-playbook playbook.yml
```

Ansible повторно скопирует файлы на виртуальную машину и выполнит запуск Docker Compose stack.

---

## 29. Основные команды для проверки

Проверить Ansible-подключение:

```bash
cd ansible
ansible app_servers -m ping
```

Запустить деплой:

```bash
ansible-playbook playbook.yml
```

Проверить контейнеры:

```bash
ssh ubuntu@IP_VM
cd /opt/task-tracker
sudo docker compose ps
```

Проверить приложение:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/db-health
```

Проверить backup:

```bash
sudo crontab -l
sudo /opt/task-tracker/backup_postgres.sh
ls -lh /opt/backups/postgres
sudo cat /var/log/postgres_backup.log
```
