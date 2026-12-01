# Markdown reference fixture

External-only verification phrase: **the file is independently editable**.

## Persian and English

فارسی با English و ۱۲۳ در یک پاراگراف. The verb «غلبه کردن» is context-dependent.

<div dir="rtl" class="fixture-accent">متن راست‌به‌چپ با <span dir="ltr">C++</span> و Persian</div>

- [x] CommonMark and GFM
- [ ] A pending item
  1. Nested
     - Indented third level
     - Another item

> The first line.
>
> Another quoted paragraph with *emphasis* and ~~strikethrough~~.

| Form | Meaning | Long heading for horizontal scrolling when the screen is narrow |
| :--- | ---: | --- |
| surmount | overcome | an obstacle |
| دشواری | difficulty | متن دو زبانه |

[C++ reference](https://isocpp.org/) · [Jump to code](#code)

![Anki Markdown offline sample](_english-zmd-sample.png)

## Code

`\( this is literal \)`

```cpp
#include <iostream>
int main() {
    std::cout << "a < b && b > c\n";
}
```

```python
def greet(name):
    return f"Hello, {name}!"
```

```text
[Collapsible_Markdown: _must-not-load.md]
\( fence literal \)
$$fence literal$$
```

## Native mathematics

Inline \( E = mc^2 \) and dollar math $a^2+b^2=c^2$.

\[
\int_0^1 x^2\,dx = \frac{1}{3}
\]

$$
\frac{a}{b}
$$

Chemical equation \( \ce{2H2 + O2 -> 2H2O} \).

<span dir="rtl">فرمول \( x_1 < x_2 \) در متن</span>

## HTML and CSS

<style>
.fixture-accent { color: rgb(33, 102, 145); font-weight: 700; }
.card-outside { color: rgb(1, 2, 3); }
</style>

<p style="text-decoration: underline">Inline CSS sample</p>
<p class="card-outside">This selector applies within this file.</p>

## Mermaid

```mermaid
flowchart LR
    A[Read] --> B[Review]
```

```mermaid
sequenceDiagram
    participant Learner
    participant Card
    Learner->>Card: Reveal answer
    Card-->>Learner: Show context
```
