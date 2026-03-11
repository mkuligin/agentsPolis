# Minimal Multi-Agent Development System

Минимальная multi-agent система на Python, в которой несколько процессов координируют работу через файловую очередь. Проект специально сделан простым: без LangChain, без брокеров сообщений, без БД, без Docker и без сложной оркестрации. Все состояние лежит на диске в директории `workspace/`.

Система подходит как исследовательский прототип для автономного пайплайна вида:

`lead -> planner -> research / coder -> reviewer -> watchdog`

По умолчанию проект настроен на `ollama` с моделью `qwen3.5:2b`, но может работать и в `mock` режиме, а также через OpenRouter.

## Идея проекта

Каждый агент запускается в отдельном процессе. Агенты не общаются напрямую. Вместо этого они:

1. читают JSON-задачи из `workspace/queue/tasks/`
2. атомарно "захватывают" подходящую задачу через rename в `.lock`
3. выполняют свою работу
4. записывают результат обратно в файловую систему
5. переводят задачу в `done`, `retry` или `failed`

Такой подход даёт несколько полезных свойств:

- простая отладка: всё состояние видно в файлах
- слабая связность: процессы изолированы друг от друга
- устойчивость к перезапуску: очередь и результаты сохраняются на диске
- минимальные зависимости: достаточно Python и `requests`

## Архитектура

### Роли агентов

- `lead-agent`
  Создаёт стартовую задачу `plan`, если очередь и архив результатов пусты.

- `planner-agent`
  Получает задачу типа `plan`, раскладывает её на подзадачи и публикует `research` и `code`. Задача `review` создаётся после успешного code-stage.

- `research-agent`
  Получает задачу `research`, делает текстовое summary и сохраняет его в knowledge memory. При необходимости может создать дополнительную `code` задачу.

- `coder-agent`
  Получает задачу `code`, просит LLM сгенерировать Python-код и пишет модуль в `workspace/project/`. Существующие файлы не перезаписывает.

- `reviewer-agent`
  Получает задачу `review`, читает несколько файлов из `workspace/project/`, просит LLM сделать review и сохраняет результат в session memory. Если код ещё не появился, задача уходит в retry/failed по стандартным правилам очереди.

- `watchdog-agent`
  Не обрабатывает обычные задачи. Он периодически проверяет "зависшие" `running` задачи, сравнивает их с TTL и переводит их в `retry` или `failed`.

### Процессная модель

Все роли стартуют из [run_system.py](C:/Users/mk/code/agentsPolis/run_system.py) через `multiprocessing.Process`. Это означает:

- падение одного процесса не ломает память других процессов
- у каждого агента свой polling loop
- доступ к общей очереди синхронизируется только через файловую систему
- основной процесс перезапускает агента после аварийного выхода и пишет это в event log

## Структура проекта

### Каталоги

- [agents](C:/Users/mk/code/agentsPolis/agents)
  Реализации агентов и общий базовый класс: [agent_base.py](C:/Users/mk/code/agentsPolis/agents/agent_base.py), [planner_agent.py](C:/Users/mk/code/agentsPolis/agents/planner_agent.py), [research_agent.py](C:/Users/mk/code/agentsPolis/agents/research_agent.py), [coder_agent.py](C:/Users/mk/code/agentsPolis/agents/coder_agent.py), [reviewer_agent.py](C:/Users/mk/code/agentsPolis/agents/reviewer_agent.py), [watchdog_agent.py](C:/Users/mk/code/agentsPolis/agents/watchdog_agent.py).

- [core](C:/Users/mk/code/agentsPolis/core)
  Инфраструктурные модули: [task_queue.py](C:/Users/mk/code/agentsPolis/core/task_queue.py), [task_schema.py](C:/Users/mk/code/agentsPolis/core/task_schema.py), [task_migrations.py](C:/Users/mk/code/agentsPolis/core/task_migrations.py), [task_payloads.py](C:/Users/mk/code/agentsPolis/core/task_payloads.py), [llm_adapter.py](C:/Users/mk/code/agentsPolis/core/llm_adapter.py).

- [scripts](C:/Users/mk/code/agentsPolis/scripts)
  Реальные entrypoint-ы и утилиты: [run_system.py](C:/Users/mk/code/agentsPolis/scripts/run_system.py), [smoke_test.py](C:/Users/mk/code/agentsPolis/scripts/smoke_test.py), [migrate_workspace.py](C:/Users/mk/code/agentsPolis/scripts/migrate_workspace.py).

- [tests](C:/Users/mk/code/agentsPolis/tests)
  Набор unit- и integration-тестов.

### Корневые entrypoint-ы

- [run_system.py](C:/Users/mk/code/agentsPolis/run_system.py)
  Совместимый entrypoint для запуска системы из корня репозитория.

- [smoke_test.py](C:/Users/mk/code/agentsPolis/smoke_test.py)
  Совместимый entrypoint smoke-теста.

- [migrate_workspace.py](C:/Users/mk/code/agentsPolis/migrate_workspace.py)
  Совместимый entrypoint для офлайн-миграции task-файлов в `workspace/`.

## Структура `workspace/`

При запуске система создаёт следующую структуру:

```text
workspace/
  queue/
    tasks/
    results/
  memory/
    runtime/
    session/
    knowledge/
  logs/
    events.jsonl
  project/
  agents/
```

### Назначение директорий

- `queue/tasks/`
  Горячая очередь. Здесь лежат активные задачи со статусами `new`, `retry` и временно `running` в виде `.lock`.

- `queue/results/`
  Архив завершённых задач. Сюда попадают `done` и `failed`.

- `memory/runtime/`
  Runtime memory. Сейчас каталог подготовлен для расширений, но базовая логика в него почти не пишет.

- `memory/session/`
  Session memory. Здесь reviewer складывает результаты review.

- `memory/knowledge/`
  Knowledge memory. Здесь research-agent сохраняет summary и заметки.

- `logs/events.jsonl`
  Последовательный журнал событий по всем агентам.

- `project/`
  Рабочая директория для сгенерированного кода.

- `agents/`
  Резервный каталог под дополнительные артефакты или future extensions.

## Формат задачи

Каждая задача хранится как JSON-файл. Пример:

```json
{
  "id": "task-123",
  "type": "plan",
  "payload": "implement simple REST authentication",
  "status": "new",
  "depth": 0,
  "retries": 0,
  "max_retries": 3,
  "ttl": 3600,
  "parent_id": "",
  "created_at": 1710000000.0,
  "updated_at": 1710000000.0
}
```

### Поля задачи

- `id`
  Уникальный идентификатор.

- `type`
  Тип работы. В системе используются `plan`, `research`, `code`, `review`.

- `payload`
  Текстовое содержимое задачи.

- `status`
  Текущее состояние задачи.

- `depth`
  Глубина вложенности. Нужна, чтобы ограничивать каскадное создание новых подзадач.

- `retries`
  Сколько раз задача уже была переотправлена в работу.

- `max_retries`
  Верхний предел повторов.

- `ttl`
  Максимальное допустимое время выполнения задачи в секундах.

- `parent_id`
  Идентификатор родительской задачи.

- `created_at`, `updated_at`, `started_at`
  Служебные таймстемпы жизненного цикла.

- `result`
  Добавляется после успешного выполнения.

- `error`
  Добавляется при `retry` или `failed`.

## Жизненный цикл задачи

Система использует следующую модель статусов:

- `new -> running -> done`
- `new -> running -> retry`
- `new -> running -> failed`

### Как работает claim

Ключевой механизм устойчивости находится в [task_queue.py](C:/Users/mk/code/agentsPolis/core/task_queue.py):

1. агент перебирает `.json` файлы в `queue/tasks/`
2. читает задачу
3. фильтрует по `type` и `status`
4. пытается переименовать `task-id.json` в `task-id.lock`

Если rename прошёл, задача считается захваченной. Если другой процесс успел раньше, `os.replace` не сработает, и агент просто перейдёт к следующей задаче.

Это и есть атомарная файловая блокировка.

### Как работает release

После выполнения агент вызывает `release_task(...)`:

- для `done` и `failed` задача переносится в `queue/results/`
- для `retry` задача возвращается из `.lock` обратно в `queue/tasks/` с обновлённым счётчиком `retries`

Таким образом, горячая очередь остаётся чистой, а завершённые результаты складируются отдельно.

## Компоненты и их взаимодействие

### `task_queue.py`

Основные функции:

- `ensure_workspace(root)`
  Создаёт все обязательные директории.

- `create_task(...)`
  Создаёт новую задачу в `queue/tasks/`.

- `list_tasks(...)`
  Возвращает список текущих файлов задач.

- `claim_task(...)`
  Ищет подходящую задачу и пытается захватить её через rename.

- `load_task(path)`
  Загружает JSON-задачу.

- `update_task(path, **changes)`
  Точечно обновляет поля задачи.

- `release_task(...)`
  Переводит задачу в новый статус и перемещает файл в нужную директорию.

- `spawn_subtasks(...)`
  Создаёт дочерние задачи на основе плана.

- `restart_expired_tasks(...)`
  Сканирует `.lock` файлы и реанимирует просроченные задачи.

- `log_event(...)`
  Пишет события в `logs/events.jsonl`.

### `llm_adapter.py`

Адаптер строится вокруг класса `LLM`:

```python
class LLM:
    def generate(self, prompt: str) -> str:
        ...
```

Поддерживаются три режима:

- `ollama`
  Отправляет POST в локальный `OLLAMA_URL`.

- `openrouter`
  Отправляет chat completion запрос в OpenRouter.

- `mock`
  Возвращает предсказуемые фиктивные ответы для оффлайн-проверок.

Задача адаптера простая: скрыть различия между бекендами и оставить агентам один и тот же интерфейс.

### `agent_base.py`

Этот модуль определяет общий контракт для всех обычных агентов.

Каждый наследник обязан реализовать:

- `can_handle(task)`
- `run_task(task)`

Что делает базовый loop:

1. пишет `agent_started` в лог
2. пытается забрать подходящую задачу
3. выполняет `run_task`
4. на успехе переводит задачу в `done`
5. на исключении считает retries и переводит задачу в `retry` или `failed`
6. пишет event в лог

Именно здесь сосредоточена общая надёжность системы.

### `planner_agent.py`

Planner получает `plan` задачу и генерирует prompt для LLM с жёстким требованием вернуть JSON-список подзадач.

Если модель возвращает невалидный JSON, агент не ломается. Вместо этого он использует fallback-план:

- `research`
- `code`
- `review`

Это важно для слабых локальных моделей, которые часто ошибаются в строгом формате.

### `research_agent.py`

Research-agent:

1. отправляет в LLM исследовательский prompt
2. сохраняет plain-text summary в `memory/knowledge/`
3. по простой эвристике может создать дополнительную `code` задачу

Эвристика сейчас минимальная: если в summary встречается слово `code`, агент добавляет новую `code` задачу, пока глубина не превысила 2. При этом агент не создаёт дубликат, если такой follow-up уже есть.

### `coder_agent.py`

Coder-agent:

1. строит slug по `payload`
2. выбирает путь в `workspace/project/`
3. проверяет, что файл не существует
4. просит LLM сгенерировать Python-код
5. убирает markdown fences, если модель их добавила
6. подставляет безопасный stub, если ответ модели слишком слабый
7. пишет итоговый модуль на диск
8. создаёт follow-up задачу `review`, если она ещё не существует

Принцип здесь консервативный: лучше сохранить stub, чем сломать пайплайн.

### `reviewer_agent.py`

Reviewer-agent:

1. читает до 5 Python-файлов из `workspace/project/`
2. обрезает каждый до 1200 символов
3. формирует prompt для review
4. если файлов нет, завершает задачу ошибкой, чтобы она ушла в retry
5. сохраняет вывод в `memory/session/`

Ограничение контекста нужно для маленьких локальных моделей и чтобы prompt не рос бесконтрольно.

### `watchdog_agent.py`

Watchdog-agent не получает задания из обычной очереди. Он просто циклически вызывает `restart_expired_tasks(...)`.

Логика такая:

- если `running` задача превысила `ttl`
- увеличить `retries`
- если лимит превышен, перевести в `failed`
- иначе перевести обратно в `retry`

Это защита от зависших процессов, сетевых зависаний и нестабильных LLM-вызовов.

### `run_system.py`

Точка входа делает несколько вещей:

1. создаёт workspace
2. запускает `lead`, `planner`, `research`, `coder`, `reviewer`, `watchdog`
3. печатает краткую информацию о старте
4. следит за дочерними процессами и перезапускает умершие агенты
5. держит основной процесс живым
6. по `Ctrl+C` или `SIGTERM` завершает дочерние процессы

`lead-agent` создаёт стартовую `plan` задачу только если:

- в `queue/tasks/` нет активных задач
- и в `queue/results/` ещё нет завершённых задач

Это предотвращает дублирование стартовой работы при повторном запуске на уже использованном workspace.

## Память и артефакты

Система специально не использует vector DB. Вся память plain-text.

### Runtime memory

`memory/runtime/` зарезервирована под временное рабочее состояние. В текущей версии почти не используется, но архитектурно оставлена как место под промежуточные данные или shared notes.

### Session memory

`memory/session/` хранит артефакты текущей сессии, например вывод reviewer-а.

### Knowledge memory

`memory/knowledge/` хранит research summary и любые текстовые знания, которые могут быть полезны следующим агентам или человеку.

## Логирование

Все события пишутся в `workspace/logs/events.jsonl`.

Пример строки:

```json
{"timestamp": "2026-03-11T04:15:09Z", "agent": "coder-agent", "event": "task_done", "task_id": "task-967ab0ecdf"}
```

Типичные события:

- `agent_started`
- `task_created`
- `task_started`
- `task_done`
- `task_retry`
- `task_failed`
- `task_requeued`
- `watchdog_cycle`
- `agent_exited`
- `agent_restarted`

Этот лог нужен для трассировки и постмортем-анализа.

## Конфигурация

### Переменные окружения

- `AGENT_WORKSPACE`
  Путь к workspace. По умолчанию `workspace`.

- `SYSTEM_GOAL`
  Стартовая цель, которую seed-ит `lead-agent`.

- `LLM_PROVIDER`
  Предпочтительный способ выбора провайдера: `ollama`, `openrouter`, `mock`.

- `LLM_BACKEND`
  Совместимый синоним для `LLM_PROVIDER`.

- `LLM_MODEL`
  Имя модели. По умолчанию `qwen3.5:2b`.

- `LLM_TIMEOUT`
  Таймаут HTTP-запроса к модели в секундах.

- `OLLAMA_URL`
  HTTP endpoint Ollama generate API.

- `OPENROUTER_URL`
  URL OpenRouter API.

- `OPENROUTER_API_KEY`
  API-ключ OpenRouter.

- `SMOKE_PROMPT`
  Prompt для [smoke_test.py](C:/Users/mk/code/agentsPolis/smoke_test.py).

### Провайдер по умолчанию

Текущая конфигурация проекта ориентирована на локальный запуск:

- `LLM_PROVIDER=ollama`
- `LLM_MODEL=qwen3.5:2b`

Если локальная модель работает на CPU, ответы могут быть очень медленными. В этом случае:

- увеличивайте `LLM_TIMEOUT`
- используйте [smoke_test.py](C:/Users/mk/code/agentsPolis/smoke_test.py) для точечной проверки
- переключайтесь на `mock`, если вам нужен быстрый dry-run логики очереди

### Миграция workspace

- `python migrate_workspace.py --check`
  Проверяет, есть ли в `workspace/` устаревшие task-файлы.

- `python migrate_workspace.py`
  Применяет миграции и переписывает task-файлы в текущую версию схемы.

## Запуск

### Установка

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Основной запуск

```powershell
python run_system.py
```

### Запуск с явной целью

```powershell
$env:SYSTEM_GOAL="implement simple REST authentication"
python run_system.py
```

### Быстрый dry-run без реальной модели

```powershell
$env:LLM_PROVIDER="mock"
python run_system.py
```

### Smoke-тест LLM с длинным таймаутом

```powershell
python smoke_test.py
```

Пример с явной моделью:

```powershell
$env:LLM_PROVIDER="ollama"
$env:LLM_MODEL="qwen3.5:2b"
python smoke_test.py
```

## Как всё взаимодействует на практике

Типичный сценарий после старта:

1. `lead-agent` создаёт `plan` задачу с текстом из `SYSTEM_GOAL`
2. `planner-agent` забирает её и создаёт `research` и `code`
3. `research-agent` пишет summary в `memory/knowledge/`
4. `coder-agent` пишет модуль в `project/` и публикует `review`
5. `reviewer-agent` анализирует код и сохраняет review в `memory/session/`
6. `watchdog-agent` следит, чтобы зависшие `.lock` задачи не остались навсегда в `running`

В результате после нескольких секунд работы вы обычно увидите:

- JSON-файлы в `queue/results/`
- Python-модули в `project/`
- исследовательские заметки в `memory/knowledge/`
- ревью в `memory/session/`
- трассировку событий в `logs/events.jsonl`

## Надёжность и принятые упрощения

Что система делает хорошо:

- сохраняет состояние на диск
- поддерживает retries и TTL
- не требует внешней БД
- не зависит от тяжёлых агентных фреймворков
- переживает перезапуск основного процесса без потери архива результатов

Что система сознательно упрощает:

- нет приоритизации задач
- нет маршрутизации между несколькими экземплярами одного типа агента
- нет общей дедупликации всех типов задач, кроме защит от дублей для follow-up `code` и `review`
- нет подтверждения человеком перед публикацией подзадач
- нет контроля схемы JSON через Pydantic или аналогичные библиотеки
- `research-agent` использует очень простую эвристику для создания `code` задач
- `coder-agent` пишет только новые файлы и не редактирует существующие

Это нормальные ограничения для минимального research prototype.

## Проверка и отладка

Полезные команды:

```powershell
python -m compileall .
```

```powershell
Get-ChildItem workspace -Recurse -File | Sort-Object FullName
```

```powershell
Get-Content workspace\logs\events.jsonl -TotalCount 80
```

```powershell
Get-ChildItem workspace\queue\results
```

Если задачи зависают:

- проверьте `ttl` и `max_retries`
- посмотрите `events.jsonl`
- откройте соответствующий JSON в `queue/results/` и поле `error`
- если работаете с CPU Ollama, увеличьте `LLM_TIMEOUT`

## Возможные следующие улучшения

- добавить CLI для ручного создания задач
- научить coder-agent обновлять существующие файлы через patch workflow
- добавить отдельный агент-синтезатор итогового отчёта
- хранить метаданные о зависимости подзадач
- реализовать health-check для процессов

## Зависимости

Список зависимостей намеренно короткий:

- `requests`

Остальное берётся из стандартной библиотеки Python.
