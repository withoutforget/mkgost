#set page(
  paper: "a4",
  margin: (left: 22mm, right: 20mm, top: 21mm, bottom: 21mm),
  header: context if counter(page).get().first() > 1 {
    set text(font: "Inter", size: 8pt)
    grid(columns: (1fr, auto),
      [mkgost / Язык разметки], [Версия 0.1])
    v(3pt)
    line(length: 100%, stroke: 0.4pt)
  },
  footer: context {
    set text(font: "Inter", size: 8pt)
    align(right)[#counter(page).display("1")]
  },
)
#set text(font: "Noto Serif", size: 10.5pt, lang: "ru")
#set par(justify: false, leading: 0.5em, spacing: 7pt)
#set heading(numbering: none)
#set raw(theme: none)
#set table(stroke: 0.35pt + luma(65%), inset: 5pt)
#set outline(indent: 11pt)
#show heading.where(level: 1): it => block(
  above: 22pt, below: 17pt,
  text(font: "Inter", size: 25pt, weight: "bold", it.body),
)
#show heading.where(level: 2): it => block(
  above: 20pt, below: 10pt,
  text(font: "Inter", size: 15pt, weight: "bold", it.body),
)
#show heading.where(level: 3): it => block(
  above: 15pt, below: 7pt,
  text(font: "Inter", size: 11pt, weight: "bold", it.body),
)
#show heading.where(level: 4): set text(
  font: "Inter", size: 10.5pt, weight: "bold",
)
#show raw: set text(font: "DejaVu Sans Mono", size: 9pt)
#show raw.where(block: true): it => block(
  width: 100%, inset: 9pt, fill: luma(97%),
  stroke: 0.35pt + luma(80%), radius: 2pt,
  above: 10pt, below: 12pt,
)[
  #set par(leading: 0.2em)
  #it
]
#show table: set text(size: 8.8pt)
#show figure.caption: set text(font: "Inter", size: 8.5pt)
#show quote.where(block: true): it => block(
  inset: (left: 10pt, right: 8pt, top: 5pt, bottom: 5pt),
  stroke: (left: 1pt),
)[#text(size: 9.5pt, it.body)]
#let book-cover(title, subtitle) = {
  set page(header: none, footer: none)
  v(21mm)
  text(font: "Inter", size: 13pt, weight: "bold")[MKGOST / 0.1]
  v(13mm)
  text(font: "Inter", size: 35pt, weight: "bold", title)
  v(8mm)
  text(size: 14pt, subtitle)
  v(16mm)
  line(length: 100%, stroke: 0.8pt)
  v(6mm)
  text(size: 10.5pt)[
    Язык разметки учебных документов.\
    Версия проекта 0.1 / 14 декабря 2026 года.
  ]
  v(1fr)
  text(size: 9pt)[
    Документ описывает текущую реализацию mkgost.\
    Нормативные правила отделены от примеров и учебных советов.\
    Исходники и примеры: github.com/withoutforget/mkgost.
  ]
  pagebreak()
}
