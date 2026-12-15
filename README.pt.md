# DJI MOV-TO-PIC EXPORT

[English](README.md) | [简体中文](README.zh-CN.md) | [한국어](README.ko.md) | [日本語](README.ja.md) | [Español](README.es.md) | **Português** | [العربية](README.ar.md)

Uma ferramenta de desktop para Windows que transforma quadros de vídeos de drones DJI em fotos de alta resolução com GPS e EXIF e exporta a trajetória de voo como KML / GPX.

Carrega um vídeo MOV/MP4 junto com o arquivo `.srt` de mesmo nome (o arquivo de telemetria gerado pelo DJI FLY quando「Video Subtitles」está ativado), permite reproduzir, pausar e avançar quadro a quadro, e exporta o quadro pausado como JPG ou PNG gravando no EXIF as coordenadas GPS, a hora de captura, os parâmetros da câmera e os direitos autorais.

---

## Por que este software existe

A resolução dos vídeos dos drones DJI aumenta constantemente. Um único quadro extraído de um vídeo 4K ou 5.1K já é uma foto de alta resolução utilizável. Assim, não é preciso tirar fotos separadas durante a filmagem, o que economiza bateria e aumenta o tempo de voo. Esta ferramenta automatiza a extração e, mais importante, transfere a telemetria registrada no arquivo de legendas da DJI para os metadados da foto.

## Recursos

**Vídeo e reprodução**
- Suporta `.mov`, `.mp4`, `.m4v`, `.avi`, `.mkv`; adição múltipla, adicionar pasta, lista com arrastar e soltar, botão «Abrir local do arquivo».
- Reproduzir / pausar / passo de quadro, barra de busca, código de tempo, pasta de saída que acompanha o arquivo selecionado.
- Decodificação por GPU (D3D11VA) ou por software, selecionável na interface com o backend ativo exibido em tempo real; se a GPU não estiver disponível, volta automaticamente ao software e avisa.
- A decodificação ocorre em uma thread separada e a prévia é reduzida ao tamanho da tela, para que a reprodução 4K / 5.1K não travar a interface.

**Exportar imagens**
- JPG (qualidade 1–100) ou PNG (sem perdas, compressão 0–9).
- Localiza o cue do SRT correspondente ao código de tempo `[start, end)` e grava estes campos EXIF:

  | Campo EXIF | Origem no SRT |
  | --- | --- |
  | GPSLatitude / GPSLongitude / GPSLatitudeRef / GPSLongitudeRef | `latitude`, `longitude` (aceita o erro de digitação `longtitude` da DJI) |
  | GPSAltitude | `abs_alt` |
  | DateTimeOriginal | linha da hora de gravação |
  | ExposureTime | `shutter` |
  | FNumber | `fnum` (valor DJI dividido por 100) |
  | ISOSpeedRatings | `iso` |
  | ExposureBiasValue | `ev` |
  | FocalLength | `focal_len` (valor DJI dividido por 10) |
  | UserComment | texto completo dos parâmetros |
  | Copyright | campo editável, padrão `Xiaolu Chu / 初晓璐` |

- Os seletores N/S e E/O determinam o sinal das coordenadas (padrão N, E).
- Duas caixas desmarcadas por padrão e nunca persistidas nas configurações: **Não gravar informações EXIF** (omite todos os metadados) e **Não gravar informações de localização** (remove apenas latitude/longitude).
- JPG usa o segmento APP1/EXIF; PNG usa o chunk padrão `eXIf` inserido após `IHDR`.
- Nome de saída: `{nome_original}_{mm}{ss}{tt}.{ext}` — `mm` minutos, `ss` segundos, `tt` centésimos de segundo (dois dígitos), ex.: `DJI_0052_000160.jpg`.

**Exportar trajetória GPS**
- Bloco dedicado «3 · Exportar trajetória GPS»: escolha KML ou GPX, hemisfério e arquivo de destino.
- KML 2.2 gera uma única trajetória `LineString` (um único Placemark), com `<TimeSpan>` entre o primeiro e o último horário UTC e descrição com a faixa de códigos de tempo SRT e o número de pontos.
- GPX 1.1 gera um `<trk>` com pontos `<trkseg>/<trkpt>` contendo `<ele>`, `<time>` UTC e o código de tempo SRT.
- Os códigos de tempo sempre aparecem em nomes/descrições; os carimbos UTC só são adicionados quando o SRT contém hora de gravação.
- Exportação em lote: selecione vários vídeos na lista e escolha em **Modo em lote** **Mesclar em um arquivo** (vários Placemark KML / trk GPX) ou **Exportar separadamente** (um arquivo por vídeo).

**Ver a trilha no mapa**
- Clique em **Ver trilha no mapa** na janela principal (ou **Arquivo → Ver trilha GPS no mapa…**) para desenhar as coordenadas GPS do arquivo de legendas em um mapa on-line interativo: linha de trilha vermelha, marcador de início verde e marcador final vermelho. Clique em qualquer ponto da trilha para ver o código de tempo, as coordenadas e a altitude.
- O mapa base oferece Amap Mapa, Amap Satélite, Mapa OSM e Satélite OSM. As trilhas dentro da China usam telhas do AMap (com correção automática WGS84 → GCJ-02); fora da China usam as do Esri, sem chave de API. O Mapa OSM usa telhas padrão do OpenStreetMap (WGS84, sem correção); o OSM não oferece imagens de satélite próprias, por isso o Satélite OSM usa o Esri World Imagery. As requisições de telhas OSM enviam um User-Agent próprio do aplicativo e respeitam os cabeçalhos de cache conforme a política de uso do OSM.
- Controle total com o mouse: roda para ampliar ou reduzir, arrastar para mover, duplo clique para ampliar, clique na trilha para ver detalhes e botão **Ajustar à trilha** que enquadra todo o percurso. O último mapa base escolhido é lembrado.
- Sincronização bidirecional com o reprodutor: a janela do mapa não é modal, então você pode continuar reproduzindo na janela principal. Enquanto o vídeo toca ou você arrasta a barra de tempo, um ponto azul marca em tempo real a posição atual na trilha (interpolada entre os pontos de GPS vizinhos) com o código de tempo, e a barra mostra o ponto atual e o código de tempo. Com **Seguir reprodução** ativado, o mapa se move para manter o ponto visível. Ao contrário, clique em qualquer ponto da trilha e o vídeo salta para esse quadro (fica nele quando pausado ou continua a partir dele).
- A janela do mapa tem seus próprios controles de reprodução (reproduzir/pausar, quadro anterior/seguinte, barra de progresso e leitura de tempo) totalmente sincronizados nos dois sentidos com os da janela principal: reproduza, pause, avance quadro a quadro ou arraste a barra em qualquer um dos lados e o outro acompanha na hora.
- Ao trocar de vídeo ou legendas na janela principal o mapa não fecha: um clipe já na lista passa a ser a trilha ativa, e reproduzir um vídeo cuja trilha não está no mapa a acrescenta ao fim. Um vídeo sem dados GPS mantém a lista existente e apenas limpa o ponto azul de posição.
- O posicionamento é inteligente: havendo espaço livre ao lado da janela principal, o mapa encosta nela sem cobri-la; com a janela principal maximizada ou em tela cheia, o mapa reduz ao tamanho mínimo e se encosta à borda da tela para obstruir o mínimo possível a imagem do vídeo, voltando para o lado da janela principal ao sair da tela cheia. Também evita o botão de exportação e os controles de reprodução, permitindo exportar imagens com vários clipes selecionados e o mapa aberto.
- No canto superior direito são exibidos em tempo real o ponto atual, o código de tempo e a altitude (interpolada entre pontos vizinhos); clicar em qualquer uma das linhas de tempo durante a reprodução salta com precisão para o quadro correspondente.
- A lista aceita seleção múltipla: várias trilhas são desenhadas juntas em cores diferentes; clicar em outra trilha colorida ou escolhê-la no seletor **Trilhas** ou na lista abaixo troca para o vídeo correspondente sem reprodução automática. A barra de espaço controla a reprodução nas duas janelas. A leitura do ponto, código de tempo e altitude no canto superior direito tem largura fixa e não se desloca durante a reprodução.
- Abaixo do mapa há uma lista com todas as trilhas exibidas (ícone colorido + item ativo em negrito) e os clipes já no mapa ficam realçados na lista de mídia. Clicar novamente em **Ver trilha no mapa** com a janela aberta atualiza o conteúdo no lugar conforme a seleção atual, sincronizando seletor, lista, realce e linhas do mapa sem trocar o vídeo nem alterar o estado da reprodução por acidente.
- A lista de trilhas ficou maior (ícones coloridos e texto ampliados). Reproduzir um vídeo cuja trilha não está no mapa a adiciona automaticamente; multisselecione e use o botão direito para remover uma ou várias, ou arraste vídeos da lista de mídia para a lista de trilhas. Política de sincronização: apenas **Ver trilha no mapa** substitui a lista; adição automática e arraste só acrescentam, o botão direito só remove, e a atualização bloqueia os sinais do seletor e da lista para não trocar o vídeo nem alterar a reprodução.
- A leitura do ponto, código de tempo e altitude no canto superior direito fica em uma linha própria alinhada à direita, com largura fixa calculada pelo idioma e pela fonte, portanto aparece completa mesmo na janela mínima de 560×420. A camada base do mapa (ladrilhos, trilhas, escala, atribuição e botões de zoom) é armazenada em cache num bitmap fora da tela; durante a reprodução apenas o marcador é desenhado sobre uma cópia do cache, sem redesenhar todos os ladrilhos a cada quadro, mantendo vídeo e mapa fluidos ao mesmo tempo.
- Os controles de reprodução ganharam um botão **Tela cheia** (vira **Sair da tela cheia** enquanto ativo; F11 / Esc também alternam). Na reprodução em tela cheia ficam só o vídeo e a barra de controles, e a janela da trilha vai automaticamente para o canto superior direito da tela. Um duplo clique em um vídeo da lista de mídia abre o mapa da trilha e inicia a reprodução. Selecionar outra trilha no mapa, no seletor de trilhas ou na lista abaixo mantém o nível de zoom e o centro do mapa atuais (sem reajustar). Ao carregar muitas trilhas selecionadas, um diálogo **Carregando trilhas** com barra de progresso mostra o avanço 1/N por trilha e a etapa «Gerando trilhas no mapa…», mantendo a interface responsiva. A janela do mapa ganha um botão Modo minimalista que deixa apenas o mapa (a janela continua redimensionável com o mouse) com um botão Voltar ao modo normal no canto superior direito do mapa; ao entrar em tela cheia, a janela da trilha abre automaticamente em modo minimalista, o mapa ajusta-se à trilha atual, ocupa cerca de 1/16 da tela e fica no canto superior direito (ao sair, o estado anterior é restaurado). Coordenadas 0.000000/0.000000 gravadas quando o drone estava sem GPS são tratadas como inválidas e ignoradas, de modo que a trilha não aparece mais na costa oeste da África nem é gravada no GPS EXIF das imagens exportadas. Além disso, dar duplo clique no vídeo entra em tela cheia e outro duplo clique sai; ao passar o mouse sobre uma trilha do mapa o ponteiro vira uma mão clicável. O mapa base adiciona Mapa OSM (blocos padrão do OpenStreetMap) e Satélite OSM (o OSM não oferece imagens de satélite próprias, por isso é usado o Esri World Imagery); a fonte Satélite Jilin-1 foi removida. Após carregar as trilhas, se algum arquivo não pôde ser carregado por faltar o SRT correspondente, por posição GPS inválida (latitude/longitude 0 ou fora do intervalo) ou porque a legenda não tinha coordenadas GPS, uma janela lista o resultado e o nome e motivo de cada arquivo com falha. Ao limpar a lista de materiais, a lista de trilhas da janela de mapa também é limpa (a janela permanece aberta). A janela de mapa agora tem um botão Tela cheia (alternar com F11 / Esc): em tela cheia a barra de ferramentas e a lista de trilhas ficam ocultas, os controles de reprodução do vídeo (reproduzir/pausar, avanço de quadro, barra de progresso e código de tempo) flutuam de forma independente no canto superior direito e permanecem sincronizados com a reprodução na janela principal, e um botão Sair da tela cheia aparece no canto superior esquerdo; ao sair, a posição e o tamanho anteriores da janela são restaurados.
- Requer conexão com a Internet. Em regiões montanhosas sem detalhes de ruas em zoom alto, o programa avisa para mudar para a vista de satélite.

**Interface**
- Sete idiomas: 中文, English, 한국어, 日本語, Español, Português, العربية (com layout RTL automático para árabe).
- Barra de menus: Arquivo / Idioma / Como obter legendas / Buy me a coffee / Sobre, além de ajuda integrada com a tela de ajuste «Video Subtitles» do DJI FLY e uma apresentação do software.

---

## Download e instalação

Baixe `DJI MOV-TO-PIC EXPORT.exe` em [Releases](https://github.com/czqs2000/DJI-MOV-TO-PIC-EXPORT/releases). É um único arquivo: não é preciso instalar Python.

Mantenha estas três imagens **na mesma pasta do exe** (lidas em tempo de execução, não incorporadas):

| Arquivo | Uso |
| --- | --- |
| `dji.jpg` | captura na ajuda «Como obter legendas» |
| `ko-fi_qrcode.jpg` | QR code de doação Ko-Fi |
| `alipay_qrcode.jpg` | QR code de doação Alipay |

Se alguma faltar, o diálogo mostra um aviso em vez de falhar.

## Início rápido

1. No DJI FLY, ative **Video Subtitles** na interface Câmera / 拍摄 (veja abaixo); após gravar, surge um `.srt` com o mesmo nome do vídeo.
2. Adicione o vídeo (deixe o `.srt` ao lado ou carregue-o manualmente).
3. Reproduza ou arraste até o quadro desejado e pause.
4. Escolha JPG/PNG, qualidade, pasta de saída, direitos autorais, hemisfério e as duas opções de EXIF.
5. Clique em **Exportar quadro atual**.
6. Para a trajetória de voo, use o bloco «Exportar trajetória GPS» e escolha KML ou GPX.
7. Para ver a trilha visualmente, clique em **Ver trilha no mapa** (ou **Arquivo → Ver trilha GPS no mapa…**) e amplie ou mova o mapa.

### Como obter as legendas da DJI

![Ajuste Video Subtitles no DJI FLY](docs/dji_fly_subtitles.jpg)

1. Abra a interface de voo no DJI FLY.
2. Mude o modo de captura para vídeo.
3. Toque em «...» no canto superior direito.
4. Selecione a aba «拍摄» (Camera na versão em inglês).
5. Ative **Video Subtitles** (视频字幕).

Após a gravação, aparece um arquivo `.srt` com o mesmo nome do vídeo.

## O formato SRT da DJI

Cada cue cobre um intervalo curto e repete a telemetria daquele quadro:

```
1
00:00:00,000 --> 00:00:00,040
<font size="28">FrameCnt : 1, DiffTime : 40ms
2026-12-13 12:00:00,000,000
[iso : 100] [shutter : 1/500.0] [fnum : 280] [ev : -0.3] [ct : 5600] [focal_len : 240] [latitude : 30.123456] [longtitude : 120.654321] [abs_alt : 123.45]</font>
```

O parser lê `latitude`, `longitude`/`longtitude`, `shutter`, `fnum`, `iso`, `ev`, `focal_len`, `abs_alt` e a linha da hora de gravação. A DJI armazena `fnum` e `focal_len` multiplicados por 100 e 10, portanto a ferramenta converte de volta. A correspondência de cue usa intervalo fechado à esquerda e aberto à direita `[start, end)`; lacunas usam o cue anterior mais próximo.

## Decodificação e desempenho

A lista «Modo de decodificação» oferece Automático (GPU primeiro) / GPU / Software, e o rótulo mostra o backend real, ex.: `FFMPEG · GPU (D3D11VA)`.

Medido com um `DJI_0052.MOV` real (HEVC 5120×2700, 29,97 fps, 1550 quadros):

| Modo | Quadros exibidos | Sincronia da linha do tempo | Bloqueio da GUI |
| --- | --- | --- | --- |
| Automático / GPU | ~21 fps | 29 fps | 0,5 ms |
| Software | ~6 fps | 18,7 fps | 0,28 ms |

A GPU entrega cerca de 3,5× mais quadros na tela. O HEVC 5.1K não atinge 30 fps porque o OpenCV precisa converter cada quadro em resolução total de volta para BGR na memória do sistema; essa cópia não pode ser evitada nesta arquitetura de arquivo único. Os quadros exportados são sempre lidos na resolução original com decodificação por software para garantir qualidade estável.

## Compilar a partir do código-fonte

- Python 3.13 (testado em 3.13.14), Windows.
- Dependências: PySide6 6.9.3, opencv-python 5.1.0.95, numpy 2.5.5, piexif, PyInstaller 6.22.3.

```bat
pip install PySide6 opencv-python numpy piexif pyinstaller
build.bat
```

`build.bat` chama o PyInstaller com `--onefile --windowed`, incorpora `app.ico` e exclui QtWebEngine/QML/Quick/tkinter. O mapa de trilha é desenhado diretamente com QPainter e baixa as telhas com QtNetwork, sem motor de navegador, então o exe continua em torno de 96 MB. `tools/fetch_wheels.py` baixa wheels offline e `tools/make_icon.py` regenera o ícone.

Execute o código com `python mov_gps_exporter.py`; os testes estão em `tests/` (ex.: `python tests/selftest.py`, `python tests/gui_track_export.py`).

## Estrutura do projeto

```
mov_gps_exporter.py     janela principal, thread de reprodução, parsing SRT, escrita EXIF, exportação
track_export.py         geração KML / GPX (apenas biblioteca padrão)
map_view.py             janela do mapa de trilha (telhas desenhadas com QPainter + QtNetwork, sem navegador)
dialogs.py              diálogos de autor / idioma / doação / ajuda de legendas / funções
i18n.py                 166 textos em 7 idiomas
menu_icons.py           ícones vetoriais desenhados à mão
menubar_style.py        correção QProxyStyle para ícone+texto no Qt6
tools/                  gerador de ícone e baixador de wheels
tests/                  autotestes, testes GUI de fumaça, benchmarks de decodificação
docs/                   imagens de documentação
```

## Limitações conhecidas

- Sem reprodução de áudio (apenas quadros de vídeo).
- A reprodução HEVC 5.1K é fluida, mas abaixo da taxa original; veja a tabela acima.
- As imagens QR não são incorporadas: ao mover o exe, mova também as três imagens.
- O mapa de trilha carrega telhas on-line; sem conexão o mapa base fica em branco, mas a exportação de quadros, EXIF e KML/GPX continua funcionando.
- Os direitos autorais em chinês são gravados em UTF-8 no EXIF (bytes corretos), mas podem aparecer corrompidos no painel de propriedades de versões antigas do Windows.
- A decodificação GPU depende do driver e do codec; em H.264 4K ambos os modos atingem 25 fps.

## Autor

**Xiaolu Chu / 初晓璐** — fotógrafo da Getty Images, entusiasta de off-road, guia bilíngue na China.

- E-mail: czqs2000@163.com
- Site: https://www.ChinaTravelBigBang.com
- Instagram: https://www.instagram.com/chinatravelbigbang/
- X: https://x.com/cntravelbigbang

Se a ferramenta for útil, você pode pagar um café ao autor via Ko-Fi ou Alipay no menu «Buy me a coffee».

---

© Xiaolu Chu / 初晓璐
