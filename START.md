# Quick Start

Проект разложен по назначению:

- [agents](C:/Users/mk/code/agentsPolis/agents) — реализации агентов
- [core](C:/Users/mk/code/agentsPolis/core) — очередь, схема задач, миграции, payload helpers, LLM adapter
- [scripts](C:/Users/mk/code/agentsPolis/scripts) — реальные entrypoint-ы и служебные утилиты
- [tests](C:/Users/mk/code/agentsPolis/tests) — unit и integration тесты

Совместимые entrypoint-ы в корне:

- [run_system.py](C:/Users/mk/code/agentsPolis/run_system.py)
- [smoke_test.py](C:/Users/mk/code/agentsPolis/smoke_test.py)
- [migrate_workspace.py](C:/Users/mk/code/agentsPolis/migrate_workspace.py)

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Main Run

```powershell
python run_system.py
```

С явной целью:

```powershell
$env:SYSTEM_GOAL="implement a tiny service"
python run_system.py
```

Быстрый dry-run без реальной модели:

```powershell
$env:LLM_PROVIDER="mock"
python run_system.py
```

## Smoke Test

```powershell
python smoke_test.py
```

## Workspace Migration

Проверить, нужны ли миграции:

```powershell
python migrate_workspace.py --check
```

Применить миграции:

```powershell
python migrate_workspace.py
```

По умолчанию утилита работает с `workspace/`, но можно передать свой путь:

```powershell
python migrate_workspace.py C:\path\to\workspace
```

## Tests

```powershell
python -m unittest -v
python -m compileall .
```

## Notes

- Новые task-файлы пишутся с `schema_version`.
- Старые task-файлы со строковым `payload` мигрируются в структурный формат автоматически при чтении и через `migrate_workspace.py`.
- `review` создаётся после успешного `code`, а не на стадии `plan`.
