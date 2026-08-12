# Acorn - Plano inicial do projeto

> Great software starts from a tiny seed.

Acorn e um sistema de controle de versao inspirado no Git, escrito em Python, com foco academico e experiencia de terminal bonita, leve e explicativa.

O objetivo principal e aprender como um VCS funciona por baixo: hashes, objetos imutaveis, snapshots, staging area, commits, branches, checkout, diff, merge e, futuramente, remotes. O Acorn nao deve ser um wrapper do Git. Ele deve implementar os conceitos centrais por conta propria.

## 1. Identidade

O tema do projeto e natureza, crescimento e arvores. A terminologia deve reforcar esse conceito sem prejudicar clareza tecnica.

| Conceito Git | Conceito Acorn | Comando/arquivo |
| --- | --- | --- |
| Repository | Grove | `.acorn/` |
| `.git/` | `.acorn/` | `.acorn/` |
| Working tree | Garden | workspace do usuario |
| Staging area | Nursery | `.acorn/index` |
| Blob | Leaf | objeto `leaf` |
| Tree | Tree | objeto `tree` |
| Commit | Acorn | objeto `acorn` |
| `git init` | Plant | `acorn plant` |
| `git status` | Health | `acorn health` |
| `git commit` | Seed | `acorn seed` |
| Log | Forest | `acorn forest` |
| Branch | Branch | `acorn branch` |
| Merge | Graft | `acorn graft` |
| Clone | Grow | `acorn grow` |
| Tag | Ring | `acorn ring` |
| Remote | Remote Grove | `acorn remote` |
| HEAD | HEAD / Crown | `.acorn/HEAD` |

Decisao inicial: manter `HEAD` como nome tecnico do arquivo para facilitar comparacao com Git. "Crown" pode ser usado em documentacao e UI, mas nao precisa virar formato interno agora.

## 2. Principios

- CLI-first: o produto principal e uma ferramenta de terminal.
- Academico por design: comandos como `--verbose`, `inspect`, `debug` e `explain` devem ajudar a entender o que acontece internamente.
- Bonito, mas leve: usar Rich para melhorar leitura sem criar uma TUI fullscreen no inicio.
- Core separado de UI: a logica de versionamento nao deve depender de Rich, Typer ou da camada de apresentacao.
- Armazenamento local primeiro: remotes entram apenas depois de objetos, commits, branches, checkout, diff e graft funcionarem localmente.
- Implementacao propria: nao usar GitPython, dulwich, pygit2 ou bibliotecas que implementem o VCS por nos.
- Formatos simples no inicio: JSON e arquivos texto sao aceitaveis para facilitar depuracao.
- Evolucao gradual: primeiro um VCS funcional e pequeno; depois sofisticacao.

## 3. Stack inicial

Linguagem:

- Python 3.12+

Bibliotecas permitidas no inicio:

- `typer`: comandos, argumentos e ajuda da CLI;
- `rich`: tabelas, paineis, cores, arvores e formatacao no terminal;
- `pytest`: testes;
- `hashlib`: SHA-256;
- `pathlib`: manipulacao de caminhos;
- `json`: index e metadados simples;
- `zlib`: compressao opcional de objetos;
- `datetime` ou `time`: timestamps;
- `difflib`: diff simples no MVP.

Bibliotecas a evitar:

- `GitPython`;
- `dulwich`;
- `pygit2`;
- qualquer biblioteca que ja implemente objetos, refs, commits ou checkout no estilo Git.

Futuro opcional:

- `prompt_toolkit`: modo interativo;
- `textual`: TUI fullscreen em `acorn ui`;
- implementacao propria de Myers Diff;
- servidor HTTP simples para remotes.

## 4. Experiencia de terminal

O Acorn deve parecer uma CLI tradicional, nao uma aplicacao fullscreen. A UI deve ser agradavel, informativa e rapida.

### Exemplo: `acorn plant`

```text
  Acorn

  Planted a new grove in:
  /home/user/project/.acorn

  Branch: main
  Status: healthy

  Great software starts from a tiny seed.
```

### Exemplo: `acorn health`

```text
Grove Health

Branch       main
Last acorn   a82f7c1 - 14 minutes ago
Nursery      2 files

Changes ready to seed
  + src/auth.py
  + src/user.py

Changes in the garden
  ~ README.md

Untracked
  ? notes.txt
```

### Exemplo: `acorn seed -m "Add authentication"`

```text
New acorn planted

  a82f7c1  Add authentication

  3 files changed
  +48  -12

  Tree:   82bc91e
  Parent: f21aa31
  Branch: main
```

### Exemplo: `acorn forest`

```text
Forest

* a82f7c1  main
| Add authentication
| Kerlon - 10 min ago
|
* 318bd82
| Create user model
|
* 82f113a
  First acorn
```

Observacao: emojis podem ser usados em documentacao e como opcao visual, mas a CLI deve funcionar bem em terminais sem suporte completo a Unicode. Planejar `--no-emoji` ou um modo ASCII no futuro.

## 5. Comandos planejados

### MVP v0.1

- `acorn plant`: inicializa `.acorn/`.
- `acorn add <path>`: adiciona arquivo ou diretorio ao Nursery.
- `acorn add .`: adiciona todos os arquivos rastreaveis.
- `acorn health`: mostra estado do Garden, Nursery e Grove.
- `acorn seed -m "mensagem"`: cria um Acorn a partir do Nursery.
- `acorn forest`: lista historico de Acorns.

### v0.2

- `acorn branch`: lista branches.
- `acorn branch <name>`: cria branch.
- `acorn checkout <branch-or-acorn>`: muda branch ou restaura snapshot.
- `acorn switch <branch>`: alternativa ergonomica para trocar branch.

### v0.3

- `acorn diff`: diff entre Garden e ultimo Acorn.
- `acorn diff --staged`: diff do Nursery.
- `acorn diff <a> <b>`: diff entre dois Acorns.

### v0.4

- `acorn graft <branch>`: merge fast-forward.
- `acorn graft <branch>` com three-way merge.
- deteccao e escrita de conflitos.

### v0.5+

- `acorn ring <name>`: cria tags.
- `acorn inspect <hash>`: visualizacao humana de objetos.
- `acorn debug object <hash>`: visualizacao crua de objetos.
- `acorn explain <command>`: explica conceitos internamente.
- `acorn remote`, `acorn push`, `acorn pull`, `acorn grow`.
- `acorn ui`: TUI opcional no futuro.

## 6. Estrutura interna do Grove

Depois de `acorn plant`, criar:

```text
.acorn/
  HEAD
  config
  index
  objects/
  refs/
    branches/
      main
    tags/
```

Versao didatica inicial opcional:

```text
.acorn/
  objects/
    leaves/
    trees/
    acorns/
```

Decisao recomendada: comecar com armazenamento por hash, parecido com Git, porque ensina melhor content-addressable storage:

```text
.acorn/
  objects/
    a4/
      79c...
    d1/
      f71...
```

Nesse modelo, um hash `a479c...` e salvo em:

```text
.acorn/objects/a4/79c...
```

## 7. Modelo de objetos

Acorn deve usar armazenamento baseado em conteudo. O mesmo conteudo sempre gera o mesmo hash.

Hash padrao:

```text
SHA-256(tipo + espaco + tamanho + byte-nulo + conteudo)
```

Exemplo conceitual:

```python
hash = sha256(b"leaf 14\0" + b'print("Hello")')
```

### Leaf

Representa o conteudo bruto de um arquivo.

Exemplo:

```text
leaf 14\0print("Hello")
```

Regras:

- objeto imutavel;
- identificado pelo hash;
- dois arquivos iguais apontam para o mesmo Leaf;
- nao armazena caminho do arquivo.

### Tree

Representa uma pasta ou snapshot de estrutura.

Exemplo serializado:

```text
tree
100644 leaf 83a7... main.py
100644 leaf 22bf... user.py
040000 tree 7fa8... models
```

Regras:

- entradas sempre ordenadas por caminho/nome;
- cada entrada aponta para Leaf ou Tree;
- mudanca em um arquivo gera novo Leaf e novas Trees no caminho ate a raiz;
- o modelo forma uma Merkle Tree.

### Acorn

Representa um commit.

Exemplo:

```text
tree 7fa83290...
parent 421da27f...
author Kerlon <kerlon@example.com>
timestamp 1786564321

Implement authentication
```

Regras:

- aponta para uma Tree raiz;
- aponta para zero, um ou mais pais no futuro;
- contem metadados de autoria;
- contem mensagem;
- e imutavel;
- seu hash identifica o estado historico.

### Branch

Branch e apenas um ponteiro para o Acorn atual.

Arquivo:

```text
.acorn/refs/branches/main
```

Conteudo:

```text
a872ea93f...
```

Isso deve ser destacado na documentacao educacional: uma branch nao contem commits; ela aponta para um commit.

### HEAD

Arquivo:

```text
.acorn/HEAD
```

Conteudo inicial:

```text
ref: refs/branches/main
```

## 8. Nursery

Nursery e a staging area do Acorn.

Fluxo:

```text
Garden
  |
  | acorn add
  v
Nursery
  |
  | acorn seed
  v
Grove
```

Formato inicial de `.acorn/index`:

```json
{
  "version": 1,
  "entries": {
    "src/main.py": {
      "hash": "83a711...",
      "mode": "100644",
      "size": 128,
      "mtime": 1786563812
    }
  }
}
```

O formato JSON e propositalmente simples para facilitar estudo e debug. Um formato binario proprio pode ser uma etapa futura.

## 9. Arquitetura Python

Estrutura sugerida:

```text
acorn/
  __init__.py
  main.py
  cli/
    __init__.py
    app.py
    plant.py
    add.py
    seed.py
    health.py
    forest.py
    branch.py
    checkout.py
    graft.py
    inspect.py
    debug.py
    explain.py
  core/
    __init__.py
    repository.py
    objects.py
    index.py
    refs.py
    tree.py
    diff.py
    merge.py
    status.py
  storage/
    __init__.py
    object_store.py
    filesystem.py
  render/
    __init__.py
    console.py
    health.py
    forest.py
    objects.py
  utils/
    __init__.py
    hash.py
    paths.py
    time.py
tests/
  test_plant.py
  test_objects.py
  test_index.py
  test_seed.py
  test_health.py
  test_forest.py
```

Regra importante:

```text
CLI -> Services/Core -> Storage
CLI -> Renderer
Core nao importa Rich
Core nao imprime no terminal
```

Exemplo de separacao:

```python
result = repository.seed(message="Add authentication")
renderer.render_seed_result(result)
```

O core retorna dados. A camada `render/` decide como apresentar.

## 10. Roadmap

### Fase 0 - Fundacao

Resultado esperado: projeto Python executavel com CLI vazia.

Tarefas:

- criar pacote Python;
- configurar Typer;
- configurar Rich;
- configurar pytest;
- configurar formatador/linter;
- criar comando `acorn --help`;
- criar documento de decisoes tecnicas.

### Fase 1 - Plant

Resultado esperado: `acorn plant` cria um Grove vazio.

Tarefas:

- detectar se ja existe `.acorn/`;
- criar `.acorn/HEAD`;
- criar `.acorn/config`;
- criar `.acorn/index`;
- criar `.acorn/objects/`;
- criar `.acorn/refs/branches/main`;
- criar testes de estrutura;
- renderizar mensagem bonita no terminal.

### Fase 2 - Object database

Resultado esperado: Acorn consegue criar e ler Leaves.

Tarefas:

- implementar hash SHA-256 deterministico;
- implementar escrita por caminho baseado em hash;
- implementar leitura de objeto;
- implementar serializacao de `leaf`;
- opcionalmente comprimir objetos com zlib;
- testar deduplicacao de conteudo.

### Fase 3 - Nursery

Resultado esperado: `acorn add` atualiza `.acorn/index`.

Tarefas:

- escanear arquivos do Garden;
- ignorar `.acorn/`;
- suportar `acorn add arquivo`;
- suportar `acorn add .`;
- calcular Leaves;
- salvar entradas no index;
- testar adicao, modificacao e caminhos invalidos.

### Fase 4 - Health

Resultado esperado: `acorn health` compara Garden, Nursery e ultimo Acorn.

Tarefas:

- detectar arquivos nao rastreados;
- detectar arquivos preparados;
- detectar arquivos modificados no Garden;
- detectar removidos;
- renderizar painel com Rich;
- manter saida clara tambem sem cores.

### Fase 5 - Seed

Resultado esperado: `acorn seed -m` cria Acorns reais.

Tarefas:

- criar Trees a partir do Nursery;
- criar objeto Acorn;
- resolver parent via HEAD;
- atualizar branch atual;
- limpar ou sincronizar index apos seed;
- exibir resumo de arquivos;
- adicionar `--verbose` para mostrar Leaves, Trees, Acorn e ref atualizada.

### Fase 6 - Forest

Resultado esperado: `acorn forest` lista historico.

Tarefas:

- ler HEAD;
- percorrer pais dos Acorns;
- imprimir hashes curtos;
- mostrar branch atual;
- preparar caminho para renderizacao de grafo simples.

### Fase 7 - Branch e checkout

Resultado esperado: branches simples e restauracao de snapshots.

Tarefas:

- criar `acorn branch`;
- criar `acorn branch <name>`;
- implementar `acorn checkout <branch>`;
- atualizar HEAD;
- reconstruir Garden a partir da Tree;
- proteger alteracoes locais nao salvas;
- adicionar `acorn switch`.

### Fase 8 - Diff

Resultado esperado: diffs textuais basicos.

Tarefas:

- `acorn diff`;
- `acorn diff --staged`;
- `acorn diff <a> <b>`;
- usar `difflib` no inicio;
- estudar LCS e Myers Diff;
- implementar Myers como etapa academica futura.

### Fase 9 - Graft

Resultado esperado: merge inicial.

Tarefas:

- implementar fast-forward;
- encontrar merge base;
- implementar three-way merge;
- escrever conflitos em arquivo;
- criar Acorn com dois pais;
- renderizar resumo do graft.

### Fase 10 - Rings, remotes e Grove

Resultado esperado: expansao pos-MVP.

Tarefas:

- `acorn ring v1.0.0`;
- `acorn remote add origin <url>`;
- `acorn grow <url>`;
- `acorn push`;
- `acorn pull`;
- servidor HTTP simples com endpoints de objetos e refs;
- projeto futuro "Grove", uma plataforma web para hospedar repositarios Acorn.

## 11. Primeiro objetivo concreto

O primeiro objetivo real do projeto e fazer este fluxo funcionar:

```sh
mkdir hello-acorn
cd hello-acorn

acorn plant
echo "hello" > hello.txt
acorn add hello.txt
acorn health
acorn seed -m "First acorn"
acorn forest
```

Saida desejada em alto nivel:

```text
Grove initialized.

Nursery:
  + hello.txt

a82f7c1
Author: Kerlon
Message: First acorn
```

Quando isso funcionar, Acorn ja sera um VCS local minimo.

## 12. Features educacionais

Essas features diferenciam o Acorn de um simples clone:

### `acorn seed --verbose`

Mostra o algoritmo acontecendo:

```text
[leaf] src/main.py
       SHA-256 8294a2...

[tree] src/
       SHA-256 a82c91...

[tree] /
       SHA-256 718fca...

[acorn]
       SHA-256 ff921b...

[ref]
       refs/branches/main -> ff921b...
```

### `acorn inspect <hash>`

Visualizacao humana de Leaf, Tree ou Acorn.

### `acorn debug object <hash>`

Mostra o objeto cru, como foi serializado.

### `acorn explain seed`

Explica o fluxo conceitual:

```text
Garden -> Nursery -> Leaves -> Trees -> Acorn -> Branch ref
```

Essa familia de comandos deve ser tratada como parte central do projeto academico.

## 13. Criterios de qualidade

- Testes para todos os comandos do MVP.
- Testes de serializacao e hashing deterministico.
- Nenhum comando deve depender do diretorio home do usuario.
- Testes devem usar diretorios temporarios.
- Erros devem ser claros e acionaveis.
- O core deve ser testavel sem terminal.
- A UI deve ser consistente, mas nao deve esconder o estado interno.

## 14. Riscos

- Misturar apresentacao Rich com regras do VCS.
- Implementar merge antes de consolidar objetos e checkout.
- Criar terminologia bonita mas confusa.
- Ignorar edge cases de filesystem.
- Deixar o index dificil de migrar.
- Tentar fazer remotes cedo demais.
- Criar TUI antes de uma CLI solida.

## 15. Decisoes iniciais assumidas

- Nome do projeto: Acorn.
- Slogan: "Great software starts from a tiny seed."
- Linguagem: Python.
- CLI: Typer.
- Renderizacao: Rich.
- Pasta interna: `.acorn/`.
- Hash: SHA-256.
- Staging area: Nursery.
- Commit: objeto Acorn.
- Comando de commit: `acorn seed`.
- Primeiro MVP: `plant`, `add`, `health`, `seed`, `forest`.

## 16. Proximas acoes

1. Criar estrutura do pacote Python.
2. Configurar dependencias.
3. Implementar `acorn --help`.
4. Implementar `acorn plant`.
5. Escrever testes do `plant`.
6. Implementar object store com Leaves.
7. Implementar Nursery em JSON.
8. Implementar `add`.
9. Implementar `health`.
10. Implementar `seed`.
11. Implementar `forest`.

