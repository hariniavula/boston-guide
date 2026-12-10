# Boston Last Call 

End-of-day food deals around Boston. Restaurants, grocery stores, cafes and bakeries list leftover food at a discount near closing time. Customers reserve it online and pay when they pick it up.

## Built with Claude Code
I'm building this whole project for my AI & Economics class with Claude Code, an AI agent that has helped me research places, write the code and style the site. This is my first time building a full product with an AI as a partner, and it has completely changed how I think about what one person can create.

## Features
- **Customers:** browse deals on a list or map, reserve items, get a pickup code, cancel if plans change
- **Store owners:** set up a store, list items with a deal price and pickup window, manage reservations
- **Bonus:** a Boston city guide at `/guide.html`

## Run it
Needs Python 3 only. There's nothing to install.

    python3 server.py

Open http://localhost:8000. To add demo stores and deals, run `python3 seed_demo.py`.

## Tech
Python (standard library only), plain HTML, CSS and JavaScript, and Leaflet for the map.

## Presentation
You can also view the project presentation by opening the Boston_Last_Call_Presentation.pdf: [Boston Last Call presentation](https://github.com/hariniavula/boston-guide/blob/main/Boston_Last_Call_Presentation.pdf)
