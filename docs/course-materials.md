# Introduction to AI course materials

Start with [Week 14](course-materials/week-14.pdf) for the scooter assignment and [the hackathon brief](../skills/references/brief.md) for the team's summary. The reading guide below connects course exercises to decisions the team needs to explain at the defense.

| Project question | Course reading | How to use it |
|---|---|---|
| How does a van find a detour? | Lecture 6, A* | Search from the next reachable junction after a closure. Exclude closed roads and use a heuristic that lower-bounds the chosen cost. A zero heuristic gives a reference result for testing. |
| How can we improve a van's stop order? | Lecture 5, hill climbing, and Tutorial 6, traveling salesman problem | Try reversing a segment of the remaining stops. Replay pickups and deliveries to check capacity and available stock before accepting a shorter route. |
| How can we compare competing optimizers? | Lab 5, exploration and exploitation | Give each method the same initial plan and evaluation budget. Compare feasible plans by distance and report unmet demand and completion time alongside distance. |
| What does the dispatcher observe and control? | Lab 2, agents and environments | List observations (station stock, van loads, road closures), actions (pick up, deliver, reroute), and performance measures before defining a new scenario. |

## Source catalog

The Drive links open the course PDFs with the viewer's existing permissions. File names follow the source collection. The two additional lecture decks are included directly in this repository.

### Lectures

- [Lecture 1.pdf](https://drive.google.com/file/d/1OEKZlzT6zNxubxX0fyRjawXI3XIKv43j/view)
- [Lecture 2.pdf](https://drive.google.com/file/d/1vSwAMjEnUUojOWpJRuYqJY2iF1pxKGIe/view)
- [Lecture 3.pdf](https://drive.google.com/file/d/1gve60RIxtRdOIfc1NB7QLowCZ-NmSGay/view)
- [Lecture 4.pdf](https://drive.google.com/file/d/1xmstA_6vU3WMzEwZqyBHSlh5x9bsexO_/view)
- [Lecture 5.pdf](https://drive.google.com/file/d/16_-L8iF_-yW_h5kPDJWkoSysFMVp4d6i/view)
- [Lecture 6.pdf](https://drive.google.com/file/d/1Ai0TIVpdgyCNZrjic6RXJLoLbofq4jHg/view)
- [Lecture 7.pdf](https://drive.google.com/file/d/16QdQEZsDmxXLjggAGL9yUa8NJCHGMqfT/view)
- [Week 9 Lecture.pdf](https://drive.google.com/file/d/1METQvyT3RvyW-TOreimT0xGBIKqsTg_N/view)
- [Week 10 Lecture.pdf](https://drive.google.com/file/d/1OW6cvhUPWvRycuMbt3ZRaEB3VnHVUXRr/view)
- [Week 11 Lecture.pdf](https://drive.google.com/file/d/15sij6FOLf6LHsjFCpxSWQ0WL0BoScKDP/view)
- [IntroAI - Lecture 11 (PDDL).pdf](https://drive.google.com/file/d/1OzqhYLORZ25wyq0QNoEwi09GaiICSLPV/view)
- [Week 13 Lecture.pdf — neural networks and the perceptron](course-materials/week-13.pdf)
- [Week 14 Lecture Slides.pdf — hackathon brief](course-materials/week-14.pdf)

### Tutorials

- [Tutorial 1.pdf](https://drive.google.com/file/d/13tzZq5JHfd-XffbVIoU9OrOGZuni_KAu/view)
- [Tutorial 2.pdf](https://drive.google.com/file/d/1HZHRAj0wUo6BbhQdKDRiVYGVTpNlRu6r/view)
- [Tutorial 3.pdf](https://drive.google.com/file/d/1WXxvXDl1_uoH7lec2723bV3webZB7XZO/view)
- [Tutorial 4.pdf](https://drive.google.com/file/d/12KzKQqmTXX30zG03vfFxYf_UTEJzMW1d/view)
- [Tutorial 5.pdf](https://drive.google.com/file/d/1VPw34aQ4Zfoar30xKfHdN-eUfh898cca/view)
- [Tutorial 6.pdf](https://drive.google.com/file/d/1z5D_NJ4YbwYFkElYmPyuEXWzQKVZpSyw/view)
- [IntroAI - Tutorial 10.pdf](https://drive.google.com/file/d/11TuLrCUVniAX2lh1BrdgY4r7MoNXhIJC/view)
- [IntroAI - Tutorial 11 (PDDL).pdf](https://drive.google.com/file/d/1w3M6RZ8dbyRfTZgyMmFjKFnoLox8-4Wn/view)

### Labs

- [Lab 1.pdf](https://drive.google.com/file/d/1zMJ9S0z495R0z6i2TtM7q-ISTxnG8IQm/view)
- [Lab 2.pdf](https://drive.google.com/file/d/1nOIB_IelCocK1fFFc7RxL6B-U7F44hab/view)
- [Lab 3 with solutions.pdf](https://drive.google.com/file/d/1k4babQkbkkeaZBtZYbuxaS-Gvu9rcNf-/view)
- [Lab 3.pdf](https://drive.google.com/file/d/18F-PPPDQc8EsLGw_FPfE46eOMc8VjB3A/view)
- [Lab 4.pdf](https://drive.google.com/file/d/1I6aR7sWb5lAqVyPGUys-2HG67iCSpqzW/view)
- [Lab 5 (without solution).pdf](https://drive.google.com/file/d/10dSImPrFakhyxNhVANSiVmPNmPgf3UCv/view)
- [Week 7 Lab.pdf](https://drive.google.com/file/d/1cpAkUpoCY49jH0T8hzzCLLLsqdYiRtE5/view)
