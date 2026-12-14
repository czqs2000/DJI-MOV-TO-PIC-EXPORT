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

`build.bat` chama o PyInstaller com `--onefile --windowed`, incorpora `app.ico` e exclui QtWebEngine/QML/Quick/tkinter para manter o exe em ~93 MB. `tools/fetch_wheels.py` baixa wheels offline e `tools/make_icon.py` regenera o ícone.

Execute o código com `python mov_gps_exporter.py`; os testes estão em `tests/` (ex.: `python tests/selftest.py`, `python tests/gui_track_export.py`).

## Estrutura do projeto

```
mov_gps_exporter.py     janela principal, thread de reprodução, parsing SRT, escrita EXIF, exportação
track_export.py         geração KML / GPX (apenas biblioteca padrão)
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
