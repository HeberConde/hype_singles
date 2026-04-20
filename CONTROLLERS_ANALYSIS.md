# 📋 Análise dos Controllers - GA Exporter

Este documento descreve a arquitetura e funcionamento de cada controller do projeto **ga-exporter**.

---

## 🗂️ Estrutura Geral

Todos os controllers seguem o padrão **MVC** (Model-View-Controller), servindo como orquestradores que:
1. Recebem comandos da UI
2. Delegam trabalho para **Services** especializados
3. Gerenciam o ciclo de vida do **Maya Standalone**

Os controllers estão localizados em: `src/controllers/`

---

## 1. MayaStandaloneController

📄 **Arquivo:** `maya_standalone_controller.py`

### Propósito
Gerencia o ciclo de vida de uma sessão **Maya Standalone** (headless), permitindo executar comandos Maya sem abrir a interface gráfica.

### Funcionalidades

| Método | Descrição |
|--------|-----------|
| `initialize()` | Inicializa o Maya Standalone e carrega plugins necessários |
| `uninitialize()` | Encerra a sessão Maya de forma limpa |
| `open_scene(path)` | Abre uma cena `.ma` ou `.mb`, sanitizando plugins legados |
| `_load_plugins_if_needed()` | Carrega plugins como Arnold, Yeti, etc. |

### Detalhes Técnicos
- **Sanitização Automática:** Remove referências a plugins legados que causam erros (`pgYetiArnoldMaya`, `vrayformaya2008`, etc.)
- **Context Manager:** Suporta uso com `with` para garantir `uninitialize()` automático
- **Cleanup:** Remove plugins desconhecidos após abrir cenas

---

## 2. MayaAnimationSceneController

📄 **Arquivo:** `maya_anim_scene_controller.py`

### Propósito
Processa cenas de **animação**, extraindo e exportando dados de personagens para uso em iluminação/render.

### Fluxo de Trabalho

```
┌──────────────────┐
│   open_scene     │ → Copia cena para cache, inicializa Maya
└────────┬─────────┘
         ▼
┌────────────────────────────┐
│ get_characters_into_scene  │ → Identifica personagens na cena
└────────┬───────────────────┘
         ▼
┌──────────────────────────────┐
│ export_characters_animation  │ → Exporta caches Alembic dos personagens
└────────┬─────────────────────┘
         ▼
┌────────────────┐
│   bake_props   │ → Bake de animações de props
└────────┬───────┘
         ▼
┌────────────────────────────────┐
│ reference_optimized_character  │ → Referencia versão otimizada do personagem
└────────┬───────────────────────┘
         ▼
┌────────────────────────┐
│  apply_animation_cache │ → Aplica cache de animação na versão otimizada
└────────┬───────────────┘
         ▼
┌──────────────┐
│  save_scene  │ → Salva cena processada
└──────────────┘
```

### Principais Métodos

| Método | Descrição |
|--------|-----------|
| `process_list(checked_processes)` | Monta lista de eventos baseado nas opções selecionadas |
| `open_scene()` | Abre cena com versionamento automático |
| `get_characters_into_scene()` | Detecta personagens usando lista de nomes esperados |
| `export_characters_animation()` | Exporta Alembic (.abc) dos personagens |
| `bake_props()` | Faz bake de animações de props |
| `reference_optimized_character()` | Adiciona referência da versão otimizada |
| `apply_animation_cache()` | Conecta cache de animação ao personagem otimizado |

---

## 3. MayaCharacterPrepController

📄 **Arquivo:** `maya_character_prep_controller.py`

### Propósito
Prepara arquivos de **personagens** (.ma) para uso em produção, aplicando configurações padrão de Yeti, limpeza e visibilidade.

### Fluxo de Trabalho

```
┌─────────────────────────────┐
│ set_target_directories()    │ → Busca arquivos .ma em pastas "master"
└────────┬────────────────────┘
         ▼
┌────────────────┐
│  open_scene()  │ → Backup + Inicializa Maya + Abre arquivo
└────────┬───────┘
         ▼
┌──────────────────┐
│  do_yeti_setup() │ → Viewport density: 0.01, Cache override: ON
└────────┬─────────┘
         ▼
┌───────────────────┐
│ do_clean_scene()  │ → Remove AOVs, references, lights
└────────┬──────────┘
         ▼
┌─────────────────┐
│ do_visibility() │ → Oculta grupos "groom" e "reference_textures"
└────────┬────────┘
         ▼
┌───────────────┐
│ save_current()│ → Salva alterações
└───────────────┘
```

### Características Especiais

- **Processamento em Batch:** Processa múltiplos arquivos `.ma` de uma vez
- **Backup Automático:** Cria cópia com timestamp antes de modificar (`_backup/`)
- **Padrão de busca:** Arquivos com padrão `*_abc_00*.ma` ou `*_00_abc*.ma`

---

## 4. MayaLightSceneController

📄 **Arquivo:** `maya_light_scene_controller.py`

### Propósito
Gerencia cenas de **iluminação/lighting**, integrando animações otimizadas e preparando para render.

### Fluxo de Trabalho Completo

```
┌──────────────────────────────────────┐
│ open_scene                           │ → Copia light scene para pasta "optimized"
└────────┬─────────────────────────────┘
         ▼
┌────────────────────────────────────┐
│ replace_to_optimized_animations    │ → Atualiza refs para cache mais recente
└────────┬───────────────────────────┘
         ▼
┌─────────────────────┐
│ locate_light_rigs   │ → Encontra rigs de luz na cena
└────────┬────────────┘
         ▼
┌────────────────────┐
│ bake_light_rigs    │ → Bake de animações/constraints de luzes
└────────┬───────────┘
         ▼
┌──────────────────────────────────┐
│ add_animation_cache_reference    │ → Referencia caches de animação
└────────┬─────────────────────────┘
         ▼
┌────────────────────┐
│ rebuild_outliner   │ → Reorganiza hierarquia do Outliner
└────────┬───────────┘
         ▼
┌───────────────────┐
│ copy_light_links  │ → Copia relações de light-linking
└────────┬──────────┘
         ▼
┌───────────────────────┐
│ adjust_render_layers  │ → Configura render layers/passes
└────────┬──────────────┘
         ▼
┌───────────────────────────────────┐
│ remove_original_animation_scene   │ → Remove elementos de animação originais
└────────┬──────────────────────────┘
         ▼
┌─────────────────┐
│ optimize_scene  │ → Roda cleanUpScene do Maya
└────────┬────────┘
         ▼
┌────────────────────┐
│ bake_fur_sequence  │ → Exporta cache Yeti para pasta cache_fur
└────────┬───────────┘
         ▼
┌─────────────────────────┐
│ save_scene              │ → Salva cena
│ save_as_render_cache    │ → Salva versão render-ready
│ submit_to_deadline      │ → Envia para farm de render
└─────────────────────────┘
```

---

## 5. MayaRenderSetupController

📄 **Arquivo:** `maya_render_setup_controller.py`

### Propósito
Configura e envia personagens para **renderização no Deadline**.

### Fluxo de Trabalho

```
┌──────────────┐
│ open_scene   │ → Abre arquivo master do personagem
└──────┬───────┘
       ▼
┌────────────────┐
│ render_setup   │ → Configura cena automaticamente (auto_prepare_scene)
└──────┬─────────┘
       ▼
┌───────────────────┐
│ send_to_renderer  │ → Submete job para Deadline
└───────────────────┘
```

### Configurações de Deadline

O método `send_to_renderer()` aceita parâmetros:

| Parâmetro | Default | Descrição |
|-----------|---------|-----------|
| `pool` | "pintinho_teste" | Pool de máquinas |
| `frame_list` | "1-10" | Frames para renderizar |
| `priority` | "50" | Prioridade do job |
| `frames_per_task` | 3 | Frames por chunk |
| `render_engine` | "arnold" | Motor de render |
| `render_group` | "GA Optimizer" | Nome do batch |

---

## 📊 Diagrama de Dependências

```mermaid
graph TD
    subgraph Controllers
        A[MayaAnimationSceneController]
        B[MayaCharacterPrepController]
        C[MayaLightSceneController]
        D[MayaRenderSetupController]
    end

    E[MayaStandaloneSession]

    subgraph Services
        S1[scene_service]
        S2[character_services]
        S3[exporter_service]
        S4[import_service]
        S5[light_scene_service]
        S6[character_prep_service]
    end

    A --> E
    B --> E
    C --> E
    D --> E

    A --> S1
    A --> S2
    A --> S3
    A --> S4

    B --> S6
    B --> S1

    C --> S1
    C --> S5

    D --> E
```

---

## 🔄 Padrão Comum: `process_list()`

Todos os controllers implementam `process_list(checked_processes)`:

1. Recebe lista de strings com processos selecionados na UI
2. Cria lista de **eventos** usando `create_new_event(name, callback)`
3. Retorna lista para execução sequencial

```python
# Exemplo de uso
controller = MayaAnimationSceneController(scene_path="/path/to/scene.ma")
events = controller.process_list(['open_scene', 'export_characters_animation', 'save_scene'])
for event in events:
    event.execute()
```

---

## 📝 Notas Adicionais

- Todos os controllers usam o sistema de **logging** localizado em `utils/logger.py`
- O `MayaStandaloneSession` é compartilhado por todos via composição
- Eventos são criados via `create_new_event()` de `controllers/utils.py`
- Configurações de personagens vêm do **database** em `utils/database.py`
