# DevOps Infrastructure Lab

[![CI](https://github.com/nemokemo/devops-infrastructure-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/nemokemo/devops-infrastructure-lab/actions/workflows/ci.yml)

Учебный демонстрационный стенд, подготовленный с помощью ИИ. Синтетические данные, не коммерческий опыт или production. Чтобы подтвердить личный практический опыт, необходимо самостоятельно пройти сценарии ниже и суметь объяснить решения.

## Архитектура

```mermaid
flowchart LR
  Client[HTTP client] --> API[Python API :8000]
  API --> DB[(PostgreSQL)]
  DB --> Volume[(Named volume)]
  Prom[Prometheus] -->|scrape /metrics| API
  Grafana[Grafana] -->|query metrics| Prom
```

Python HTTP API → PostgreSQL (внутренняя сеть Docker Compose, именованный том). Prometheus опрашивает /metrics, Grafana отображает доступность API и HTTP-статусы. Сервис работает не от root. Порты опубликованы только на 127.0.0.1. Пароли демонстрационные; в production нужны secret manager, TLS, ротация и контроль доступа.

## Запуск (Windows 10/11)
Установите Docker Desktop с WSL2, запустите приложение, распакуйте ZIP и откройте PowerShell в папке с compose.yaml. Команды:

```powershell
docker version
docker compose config
docker compose up --build -d --wait
docker compose ps
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/ready
Invoke-RestMethod -Method Post -Uri http://localhost:8000/events -ContentType 'application/json' -Body '{"name":"first-event"}'
Invoke-RestMethod http://localhost:8000/events
curl.exe http://localhost:8000/metrics
```
Если порт занят, измените только левую часть публикации порта в compose.yaml. Если компоненты не поднялись — docker compose ps -a, docker compose logs --tail 50 api db. Не удаляйте том с данными. Для локального Python unit test при наличии Python 3.12: python -m unittest -v (БД замокирована).

Мониторинг: http://localhost:9090/targets → api должен быть UP; запросы `up{job="api"}` и `sum by (status) (rate(lab_http_requests_total[1m]))`. Grafana: http://localhost:3000, admin / local_demo_only → Dashboards → Local API health. Сделайте несколько самопроверок API, подождите 1 минуту. Метрика up проверяет доступность scrape-эндпоинта, а не готовность БД. /ready — проверка БД; HTTP 503 попадёт в метрики после запросов. Это намеренное разделение liveness и readiness.

## Резервное копирование и проверка восстановления
В PowerShell, без бинарной перенаправляющей записи:

```powershell
docker compose exec -T db pg_dump -U lab -d lab -Fc -f /tmp/lab.dump
docker compose cp db:/tmp/lab.dump ./lab.dump
docker compose exec -T db createdb -U lab lab_restore
docker compose cp ./lab.dump db:/tmp/lab.dump
docker compose exec -T db pg_restore -U lab -d lab_restore /tmp/lab.dump
docker compose exec -T db psql -U lab -d lab -c 'SELECT * FROM events;'
docker compose exec -T db psql -U lab -d lab_restore -c 'SELECT * FROM events;'
```
Сравните строки. Для повторной проверки создайте другую тестовую БД. В рабочую БД не восстанавливайте поверх, не удаляйте данные. Команда docker compose down останавливает стенд, оставляя том; docker compose down -v удаляет том и данные — не используйте её без намеренной очистки учебной БД.

## Runbook: остановка БД (без потери данных)
1. До инцидента: запишите UTC время, результат /ready и количество строк.
2. Выполните docker compose stop db. Проверьте curl.exe -i http://localhost:8000/health, /ready, /events: ожидается health 200, остальные 503. Проверьте docker compose ps -a и docker compose logs --tail 30 api db.
3. Гипотеза: приложение работает, недоступна DB-зависимость, не проблема HTTP. Проверить состояние контейнера, затем docker compose start db.
4. Повторить docker compose ps, /ready и /events. Убедиться, что запись сохранилась, отметить время восстановления и описать причину. Не менять данные ради тренировки.
5. Напишите короткий postmortem: воздействие, хронология, диагностика, восстановление, что улучшить. В production действия и эскалация по регламенту.

## CI
Workflow в .github/workflows/ci.yml запускает unit tests, Compose с настоящей БД, проверку метрик, инцидент и восстановление, pg_dump/pg_restore с проверкой данных, создание снимка Grafana. Результаты и логи доступны в Actions → run → Artifacts после выполнения. Зелёный статус и артефакты подтверждают запуск в CI, не production deployment.

## Что показать после личного выполнения
Скрин docker compose ps, результаты /ready, добавленное событие, Grafana после трафика, лог инцидента, успешное восстановление в отдельную БД; документировать даты и собственный вклад.

## 8 вопросов для пробного собеседования
1. Чем image отличается от container? Почему тег не равен digest?
2. Почему db недоступна снаружи и как DNS Compose разрешает имя db?
3. Почему health 200 при остановленной БД, а ready 503?
4. Как том сохраняет данные при пересоздании контейнера?
5. Что означает up и чем отличается rate от накопительного counter?
6. Как проверить инцидент и доказать восстановление без потери данных?
7. Почему SQL параметризован, пароли demo нельзя использовать в production?
8. Что проверяет CI? Какие улучшения: алерты /ready, TLS, версии образов по digest, CI rollback, секреты, нагрузочные тесты?

## Проверка и ограничения
В среде подготовки прошли 8 HTTP-тестов с mock БД через настоящий локальный HTTP сервер. Синтаксически проверены YAML и JSON. Полный Docker-запуск выполняется отдельно в CI; актуальный результат см. на странице Actions. Учебная инфраструктура, не commercial production.
