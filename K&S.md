## 1. Введение

Сейчас проект запускается на виртуальной машине с помощью Docker Compose. В Docker Compose описаны два основных сервиса:

* `app` — Web-приложение на FastAPI;
* `db` — база данных PostgreSQL.

Цель данного документа — показать, как такой стек мог бы выглядеть в Kubernetes, какие Kubernetes-сущности для этого потребуются и почему для разных компонентов используются разные типы объектов.

Документ является теоретическим концептом. Он не описывает полностью готовый production Kubernetes-кластер, а показывает архитектурный подход к переносу текущего Docker Compose проекта в Kubernetes.

---

## 2. Текущая архитектура Docker Compose

В текущей реализации приложение состоит из двух контейнеров.

Первый контейнер — это FastAPI-приложение. Оно принимает HTTP-запросы, обрабатывает их и обращается к базе данных PostgreSQL.

Второй контейнер — это PostgreSQL. Он хранит данные приложения: таблицы, записи, индексы и другую информацию.

Упрощенная схема текущей архитектуры:

```text
User / Client
      |
      v
FastAPI application container
      |
      v
PostgreSQL container
      |
      v
Docker volume postgres_data
```

В Docker Compose приложение подключается к базе данных по имени сервиса:

```text
DB_HOST=db
```

Это работает потому, что Docker Compose создает внутреннюю сеть и позволяет контейнерам обращаться друг к другу по именам сервисов.

Для хранения данных PostgreSQL используется Docker volume:

```text
postgres_data
```

Он подключается в контейнер PostgreSQL по пути:

```text
/var/lib/postgresql/data
```

---

## 3. Целевая архитектура Kubernetes

В Kubernetes этот стек будет состоять не из одного файла `docker-compose.yml`, а из набора Kubernetes-сущностей.

Основные компоненты:

* Pod;
* Deployment;
* StatefulSet;
* Service;
* PersistentVolume;
* PersistentVolumeClaim;
* ConfigMap;
* Secret;
* CronJob.

Упрощенная схема Kubernetes-архитектуры:

```text
User / Client
      |
      v
Service for FastAPI
      |
      v
Deployment
      |
      v
FastAPI Pod
      |
      v
Service for PostgreSQL
      |
      v
StatefulSet
      |
      v
PostgreSQL Pod
      |
      v
PersistentVolumeClaim
      |
      v
PersistentVolume
```

---

## 4. Pod

Pod — это минимальная единица запуска в Kubernetes.

Внутри Pod обычно запускается один контейнер. В данном проекте можно выделить два основных типа Pod’ов:

* Pod с FastAPI-приложением;
* Pod с PostgreSQL.

Важно понимать, что в Kubernetes Pod обычно не создается напрямую вручную. Вместо этого Pod’ами управляют более высокоуровневые сущности:

* Deployment управляет Pod’ами Web-приложения;
* StatefulSet управляет Pod’ами базы данных.

Если Pod упадет или будет удален, Kubernetes сможет создать новый Pod на основе описания в Deployment или StatefulSet.

---

## 5. Deployment для FastAPI-приложения

Для FastAPI-приложения используется сущность Deployment.

Deployment подходит для stateless-приложений. Stateless-приложение — это приложение, которое не хранит важные данные внутри своего контейнера.

В данном проекте FastAPI-приложение:

* принимает HTTP-запросы;
* обрабатывает бизнес-логику;
* обращается к PostgreSQL;
* не хранит данные внутри контейнера.

Все важные данные находятся в PostgreSQL. Поэтому Pod с FastAPI можно безопасно пересоздавать, обновлять и масштабировать.

Deployment позволяет:

* задать количество реплик приложения;
* автоматически пересоздавать упавшие Pod’ы;
* откатывать неудачные обновления;
* масштабировать приложение горизонтально.

Например, в Kubernetes можно указать:

```yaml
replicas: 2
```

Это означает, что Kubernetes должен поддерживать две работающие копии FastAPI-приложения.

Если один Pod упадет, Kubernetes увидит, что вместо двух Pod’ов работает только один, и автоматически создаст новый.

---

## 6. StatefulSet для PostgreSQL

Для PostgreSQL используется сущность StatefulSet.

PostgreSQL является stateful-компонентом, потому что база данных хранит важное состояние:

* таблицы;
* записи;
* индексы;
* транзакции;
* служебные файлы базы данных.

Для базы данных важно не только запустить контейнер, но и сохранить его данные после перезапуска или пересоздания Pod.

StatefulSet подходит для PostgreSQL, потому что он предоставляет:

* стабильные имена Pod’ов;
* стабильную сетевую идентичность;
* предсказуемое подключение постоянного хранилища;
* порядок запуска и остановки Pod’ов.

Например, Pod’ы StatefulSet могут иметь имена:

```text
postgres-0
postgres-1
postgres-2
```

Такие стабильные имена важны для баз данных, особенно при настройке репликации.

---

## 7. Почему PostgreSQL лучше запускать через StatefulSet, а не Deployment

Deployment лучше подходит для stateless-приложений. Если Pod Web-приложения будет удален, Kubernetes просто создаст новый Pod, и приложение продолжит работать, потому что данные хранятся не в самом Web-приложении, а в базе данных.

Для PostgreSQL такой подход хуже. База данных хранит состояние, поэтому ей нужны:

* постоянное хранилище;
* стабильная идентичность Pod;
* корректное подключение volume;
* предсказуемое поведение при перезапуске;
* возможность настройки primary/replica схемы.

Если использовать Deployment для PostgreSQL, Kubernetes будет относиться к базе как к обычному stateless-приложению. Это может усложнить работу с постоянными данными и репликацией.

Поэтому для PostgreSQL правильнее использовать StatefulSet.

Кратко:

```text
FastAPI → Deployment, потому что приложение stateless.
PostgreSQL → StatefulSet, потому что база данных stateful.
```

---

## 8. Service

Service — это Kubernetes-сущность, которая создает стабильную точку доступа к Pod’ам.

Pod’ы в Kubernetes могут пересоздаваться и получать новые IP-адреса. Поэтому нельзя надежно подключаться напрямую к IP конкретного Pod.

Service решает эту проблему. Он имеет постоянное DNS-имя внутри кластера и перенаправляет трафик на подходящие Pod’ы.

Service находит Pod’ы с помощью labels и selectors.

Например, Pod PostgreSQL может иметь label:

```yaml
app: postgres
```

А Service для PostgreSQL может иметь selector:

```yaml
selector:
  app: postgres
```

Это означает, что Service будет отправлять трафик на Pod’ы с label `app=postgres`.

---

## 9. Service для Web-приложения

Для FastAPI-приложения нужен отдельный Service.

Он будет направлять HTTP-трафик на Pod’ы FastAPI-приложения.

Упрощенная схема:

```text
Client
  |
  v
task-tracker-app-service
  |
  v
FastAPI Pod
```

Если у приложения будет несколько реплик, Service сможет распределять трафик между несколькими Pod’ами.

Например:

```text
task-tracker-app-service
      |
      +--> app-pod-1
      +--> app-pod-2
```
---

## 10. Service для PostgreSQL

Для PostgreSQL также нужен Service.

Он нужен для того, чтобы FastAPI-приложение могло подключаться к базе по стабильному имени.

В Docker Compose приложение подключалось к базе так:

```text
DB_HOST=db
```

В Kubernetes это можно представить так:

```text
DB_HOST=postgres-service
```

Схема:

```text
FastAPI Pod
    |
    v
postgres-service:5432
    |
    v
PostgreSQL Pod
```

---

## 11. PersistentVolume и PersistentVolumeClaim

Для PostgreSQL необходимо постоянное хранилище.

В Docker Compose для этого используется volume:

```text
postgres_data
```

В Kubernetes аналогичная задача решается через PersistentVolume и PersistentVolumeClaim.

PersistentVolume, или PV, — это реальное постоянное хранилище. Это может быть диск на сервере, сетевое хранилище или cloud disk.

PersistentVolumeClaim, или PVC, — это запрос приложения на постоянное хранилище.

Простая разница:

```text
PV  — это сам диск.
PVC — это заявка на диск.
```

PostgreSQL Pod обычно использует PVC, а Kubernetes связывает этот PVC с подходящим PV.

Схема:

```text
PostgreSQL Pod
      |
      v
PersistentVolumeClaim
      |
      v
PersistentVolume
      |
      v
Real storage
```

PostgreSQL хранит свои данные в директории:

```text
/var/lib/postgresql/data
```

Поэтому в Kubernetes постоянный volume должен быть подключен именно к этой директории.

---

## 12. ConfigMap

ConfigMap используется для хранения обычных настроек приложения.

В данном проекте в ConfigMap можно вынести:

```text
DB_HOST
DB_PORT
DB_NAME
DB_USER
```

Например:

```text
DB_HOST=postgres-service
DB_PORT=5432
DB_NAME=appdb
DB_USER=appuser
```

ConfigMap удобен тем, что настройки отделяются от Docker image приложения.

Если нужно изменить имя базы или host базы, не нужно пересобирать Docker image. Достаточно изменить ConfigMap и перезапустить Pod’ы.

---

## 13. Secret

Secret используется для хранения чувствительных данных.

В данном проекте в Secret нужно вынести пароль от PostgreSQL:

```text
DB_PASSWORD
POSTGRES_PASSWORD
```

Secret нужен потому, что пароли не рекомендуется хранить как обычные переменные в ConfigMap.

---

## 14. CronJob для backup PostgreSQL

В текущем проекте backup PostgreSQL выполняется Bash-скриптом, который запускается через cron на виртуальной машине.

В Kubernetes аналогом cron является CronJob.

CronJob позволяет запускать Pod по расписанию.

Например, можно настроить CronJob, который каждый день в 03:00 будет:

* запускать временный Pod;
* выполнять `pg_dump`;
* архивировать дамп через `gzip`;
* сохранять backup в отдельное хранилище.

Упрощенная схема:

```text
CronJob
   |
   v
Temporary backup Pod
   |
   v
pg_dump from postgres-service
   |
   v
backup file
```

Важно: в Kubernetes backup-файлы нужно сохранять не внутри временного Pod, потому что после завершения Pod может быть удален. Для backup нужно использовать постоянное хранилище или внешнее object storage.

---

## 15. Как Kubernetes-сущности связаны между собой

Kubernetes-сущности связываются между собой несколькими способами.

Основные механизмы связи:

* labels и selectors;
* ссылки по имени объекта;
* DNS-имена Service;
* namespace.

Service находит Pod’ы через labels и selectors.

Например:

```text
Service selector: app=postgres
Pod label:        app=postgres
```

ConfigMap и Secret подключаются к Deployment или StatefulSet по имени.

Например:

```text
configMapRef name: task-tracker-config
secretRef name: task-tracker-secret
```

PVC подключается к Pod через имя claim.

Например:

```text
claimName: postgres-data
```

Приложение подключается к PostgreSQL через DNS-имя Service.

Например:

```text
DB_HOST=postgres-service
```

Обязательных названий почти нет. Объекты можно называть по-разному, но если одна сущность ссылается на другую по имени, эти имена должны совпадать.

---

## 16. Пример структуры Kubernetes-манифестов

В реальном Kubernetes-проекте файлы могли бы быть организованы так:

```text
k8s/
├── namespace.yaml
├── configmap.yaml
├── secret.yaml
├── app-deployment.yaml
├── app-service.yaml
├── postgres-statefulset.yaml
├── postgres-service.yaml
├── postgres-pvc.yaml
└── postgres-backup-cronjob.yaml
```

Назначение файлов:

| Файл                           | Назначение                                       |
| ------------------------------ | ------------------------------------------------ |
| `namespace.yaml`               | Создает отдельное пространство для проекта       |
| `configmap.yaml`               | Хранит обычные настройки                         |
| `secret.yaml`                  | Хранит пароли                                    |
| `app-deployment.yaml`          | Описывает запуск FastAPI-приложения              |
| `app-service.yaml`             | Дает доступ к FastAPI Pod’ам                     |
| `postgres-statefulset.yaml`    | Описывает запуск PostgreSQL                      |
| `postgres-service.yaml`        | Дает внутреннее имя для подключения к PostgreSQL |
| `postgres-pvc.yaml`            | Запрашивает постоянное хранилище для PostgreSQL  |
| `postgres-backup-cronjob.yaml` | Описывает backup PostgreSQL по расписанию        |

---

## 17. Варианты репликации PostgreSQL

Репликация PostgreSQL нужна для повышения надежности базы данных, распределения нагрузки на чтение и выполнения backup без сильной нагрузки на основную базу.

Репликация означает, что данные из основной базы копируются на одну или несколько дополнительных баз.

Обычно используется схема:

```text
Primary → Replica
```

Primary принимает операции записи:

```text
INSERT
UPDATE
DELETE
```

Replica получает копии изменений и может использоваться для чтения или backup.

---

## 18. Вариант 1: один PostgreSQL Pod

Самый простой вариант — использовать один PostgreSQL Pod внутри StatefulSet и один PVC для хранения данных.

Схема:

```text
StatefulSet postgres
      |
      v
postgres-0
      |
      v
PVC postgres-data
```

Плюсы:

* простая настройка;
* подходит для учебного проекта;
* легко понять и поддерживать.

Минусы:

* нет высокой доступности;
* при падении базы приложение временно не работает;
* нет масштабирования чтения;
* backup нагружает единственную базу.

Этот вариант подходит для demo-проекта, но не является полноценным production-решением.

---

## 19. Вариант 2: Primary + Read Replica

Более надежный вариант — использовать одну основную базу и одну replica.

Схема:

```text
postgres-0 — primary
postgres-1 — read replica
```

Primary принимает запись, а replica получает копии изменений.

Запись:

```text
FastAPI → primary
```

Чтение может идти на replica:

```text
FastAPI → replica
```

Плюсы:

* можно снизить нагрузку на primary;
* можно выполнять backup с replica;
* есть основа для отказоустойчивости.

Минусы:

* нужна настройка PostgreSQL-репликации;
* нужен механизм failover;
* replica может отставать от primary.

---

## 20. Вариант 3: Primary + несколько Read Replicas

Для более нагруженных систем можно использовать несколько read replicas.

Схема:

```text
postgres-0 — primary
postgres-1 — read replica
postgres-2 — read replica
```

Primary принимает все операции записи. Реплики могут использоваться для чтения.

Плюсы:

* можно масштабировать чтение;
* можно распределить нагрузку;
* можно выделить отдельную replica для backup;
* выше отказоустойчивость.

Минусы:

* сложнее настройка;
* нужен балансировщик для чтения;
* нужно контролировать replication lag;
* нужен механизм автоматического failover.

Replication lag — это задержка между записью данных в primary и появлением этих данных на replica.

---

## 21. Синхронная и асинхронная репликация

В PostgreSQL можно рассматривать два основных подхода к репликации:

* асинхронная репликация;
* синхронная репликация.

При асинхронной репликации primary подтверждает запись приложению сразу после записи у себя. Replica получает изменения немного позже.

Плюсы асинхронной репликации:

* быстрее запись;
* меньше задержка для приложения;
* проще использовать.

Минусы:

* при падении primary часть последних изменений может не успеть попасть на replica.

При синхронной репликации primary подтверждает запись только после того, как replica тоже подтвердила получение данных.

Плюсы синхронной репликации:

* меньше риск потери данных.

Минусы:

* запись становится медленнее;
* если replica работает медленно, primary тоже может тормозить;
* настройка сложнее.

---

## 22. PostgreSQL Operator

В Kubernetes одного StatefulSet с несколькими replicas недостаточно для полноценной PostgreSQL-репликации.

Если просто указать:

```yaml
replicas: 3
```

это создаст три Pod’а, но не настроит PostgreSQL как primary/replica кластер.

PostgreSQL должен знать:

* какой Pod является primary;
* какие Pod’ы являются replicas;
* как replicas подключаются к primary;
* что делать при падении primary;
* как выполнить failover.

Kubernetes сам по себе управляет Pod’ами, но не знает всей внутренней логики PostgreSQL.

Для учебного проекта достаточно описать один PostgreSQL Pod в StatefulSet. Для production-среды предпочтительнее использовать PostgreSQL Operator.
