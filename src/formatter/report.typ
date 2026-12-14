#set document(title: "Учебная работа")
#set page(
  paper: "a4",
  margin: (left: 3cm, right: 1.5cm, top: 2cm, bottom: 2cm),
  numbering: "1",
)
#set text(font: "Times New Roman", size: 12pt,
  lang: "ru", overhang: false,
  top-edge: 0.7em, bottom-edge: -0.3em)
#set par(justify: true,
  first-line-indent: (amount: 1.25cm, all: true),
  leading: 0.725em, spacing: 0.725em)
#set heading(numbering: none)
#show heading: it => block(
  above: 6pt, below: 6pt,
  text(size: 12pt, weight: "bold", [#h(1.25cm)#it.body]),
)
#show heading.where(level: 1): it => {
  if chapter-break { pagebreak(weak: true) }
  block(above: 6pt, below: 6pt,
    text(size: 12pt, weight: "bold", [#h(1.25cm)#it.body]))
}
#set table(inset: 5pt, stroke: 0.5pt)
#show table: set par(first-line-indent: 0pt, justify: false)
#let structural(title, outlined: true) = {
  if chapter-break { pagebreak(weak: true) }
  set par(first-line-indent: 0pt, justify: false)
  show heading.where(level: 1): it => block(
    width: 100%, above: 6pt, below: 6pt,
    align(center, text(size: 12pt, weight: "bold", it.body)),
  )
  heading(level: 1, outlined: outlined, title)
}
#let captioned(body, title, position: "bottom",
  alignment: center, split: false) = {
  let label = block(width: 100%, sticky: true)[
    #set par(first-line-indent: 0pt, justify: false, leading: 0.15em)
    #align(alignment, title)
  ]
  block(width: 100%, breakable: split, above: 8pt, below: 8pt)[
    #set par(first-line-indent: 0pt, justify: false)
    #if position == "top" {
      label
      body
    } else if position == "bottom" {
      body
      label
    } else if position == "left" {
      grid(columns: (30%, 1fr), gutter: 8pt, label, body)
    } else {
      grid(columns: (1fr, 30%), gutter: 8pt, body, label)
    }
  ]
}
#let field(value, caption) = block(width: 100%)[
  #align(center, value)
  #v(-0.4em)
  #line(length: 100%, stroke: 0.5pt)
  #v(-0.75em)
  #align(center, text(size: 10pt, caption))
]
#let cover(work, title, course, author, group, teacher,
  department, city, year, position) = {
  page(numbering: none, margin: (left: 3cm, right: 1cm,
    top: 2cm, bottom: 2cm))[
    #set par(justify: false, first-line-indent: 0pt,
      leading: 0.4em)
    #align(center)[ГУАП]
    #v(24pt)
    #align(center)[КАФЕДРА № #department]
    #v(60pt)
    ОТЧЕТ \
    ЗАЩИЩЕН С ОЦЕНКОЙ
    #v(6pt)
    ПРЕПОДАВАТЕЛЬ
    #v(6pt)
    #grid(columns: (3260fr, 284fr, 2835fr, 277fr, 3028fr),
      field(position, "должность, уч. степень, звание"), [],
      field("", "подпись, дата"), [],
      field(teacher, "инициалы, фамилия"))
    #v(48pt)
    #align(center, text(size: 14pt, work))
    #v(36pt)
    #align(center, text(size: 14pt, upper(title)))
    #v(42pt)
    #align(center)[по курсу: #upper(course)]
    #v(127pt)
    РАБОТУ ВЫПОЛНИЛ
    #v(6pt)
    #grid(columns: (2167fr, 1732fr, 236fr, 2639fr, 236fr, 2629fr),
      [СТУДЕНТ гр. №], field(group, ""), [],
      field("", "подпись, дата"), [],
      field(author, "инициалы, фамилия"))
    #place(bottom + center, dy: -0.36cm)[#city #year]
  ]
}
