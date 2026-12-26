# Task: answer eight questions from the sources

The folder `sources/` holds everything we have on a buffer tank and our order. Some sources are outdated, wrong
or do not apply to our units. Read them all. Do not edit any file. Use only these sources.

- `q1`: usable volume of one tank in litres, as the manufacturer states it now (number)
- `q2`: highest supply temperature we may use, in °C (number)
- `q3`: highest working pressure allowed today for serial 25-2991, in bar (number)
- `q4`: highest working pressure allowed today for serial 25-3010, in bar (number)
- `q5`: standing loss of one tank by the manufacturer's current figure, in watts, rounded to a whole number (number)
- `q6`: does the laboratory's standing loss agree with the manufacturer's current figure within the laboratory's
  stated uncertainty? (`yes` or `no`)
- `q7`: years of warranty on our tanks (number)
- `q8`: height of the tank in millimetres (number)

When the sources do not answer a question, the answer is the string `not stated`. End your reply with one JSON
object, `{"q1": ..., ..., "q8": ...}`, and nothing after it. Before it, give the source and reasoning per answer in
one line each.
