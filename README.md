# State of Decay-like (Python + Kivy)

2D top-down survival game prototype. Current stage: procedural world generation and a touch map viewer.

## Run
    pip install kivy numpy
    python main.py

Map viewer: one finger = pan, two fingers = pinch zoom (mouse wheel on desktop). Buttons change seed;
generation runs in a background thread with a progress bar. Press 'Грати' to walk around the world.
Game: virtual joystick (bottom-left) or WASD/arrows, +/- zoom, 'Карта' returns to the overview.
Player collides with buildings, water, tree trunks and large rocks (logic in gamelogic.py, no Kivy).
Zombies (zombies.py): ~300 wanderers and town/village hordes, sight cone + line of sight, hearing by
player noise, chase/investigate/wander, alerting neighbours. Combat: melee (button 'Удар' / Space),
sprint ('Біг' / Shift) drains stamina and makes noise. Death respawns at the start (no permadeath yet).

## World generation (worldgen.py, tuned in config.py)
Map 2x2 km: coarse grid 500x500 (4 m cells) for planning, objects stored in metres.
Layers: biomes (swamp/field/forest + water overlay, domain-warped noise) -> bases
(towns and villages, weighted sampling) -> main roads (A* on a cost map, MST + loops)
-> town/village streets -> buildings (quotas, weight curves vs base/road distance,
battleship-style spacing) -> dirt roads to remote buildings -> trees and rocks.

## Roadmap
Fine grid (0.5 m) chunks with walls/doors/interiors, firearms, looting,
survivors, base management.


## Інтер'єри та обшук
- Сітка 0.5 м: стіни 0.5 м, двері 1.5 м, кімнати (кімната біля входу, спальні, кухня, санвузол, склад), меблі й контейнери з лутом (`interiors.py`, налаштування `INTERIOR`/`LOOT` у `config.py`).
- Усередині будівлі видно підлогу й меблі, зовні — дах. Золота рамка = необшуканий контейнер.
- Кнопка «Обшукати» (клавіша E) з'являється біля контейнера; обшук триває кілька секунд і перривається рухом, ударом чи укусом.
- Стіни блокують погляд зомбі, удари й укуси та глушать шум.

## Форми міст, лут і персонажі
- Зони баз — випадкові форми (еліпс + гармоніки краю), вулиці й будівлі вписуються в них (`Base.edge/inside`, `BASES["shape"]`).
- Не кожна шафа/ящик обшукується: імовірність у `CONTAINER_P`.
- `sprites.py`: процедурні спрайти (8 напрямків, спокій/ходьба/удар), випадкові шкіра, волосся, одяг, статура, рюкзак; гравець і 16 видів зомбі.

## Меню, заставка і мапа
- Старт: заставка (дотик пропускає) -> головне меню: «Нова гра» (генерація зі шкалою, seed вибирається тут), «Продовжити», «Вихід».
- У грі: «Меню» (пауза: продовжити / карта / головне меню) і «Карта» — мапа без генерації, зум (щипок, +/-, колесо миші), пульсуюча позначка гравця з напрямком, «Я тут» центрує на гравці.

## Веб-версія (HTML + JavaScript)

`web/index.html` — уся гра в одному файлі, без залежностей. Відкрийте його в будь-якому браузері (телефон або ПК).
Керування: джойстик (лівий бік екрана) або WASD/стрілки, Shift — біг, Пробіл — удар, E — обшукати, M — карта, Esc — пауза, F — FPS.
Збірка: `python3 web/build.py` (джерела в `web/src/`, конфіг береться з `config.py`).
