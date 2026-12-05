"""Seed the database with realistic community crisis reports.

Data is grouped into *clusters* (several differently-phrased reports about the
same incident in the same city/district/category, close in time) plus
*noise* (isolated reports that should NOT cluster with anything).

Usage:
    python manage.py seed_posts
    python manage.py seed_posts --clear
    python manage.py seed_posts --clear --seed 42 --jitter 10
"""
import random
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from locations.models import Area, City
from locations.utils import CITY_SEARCH_ALIASES, normalize_text
from posts.models import Post

C = Post.Category

# Each entry: (city, district, category, description, minutes_ago)
SEED_DATA = [
    # =====================================================================
    # WARSAW
    # =====================================================================

    # --- Warsaw / Mokotów — electricity blackout ---
    ("Warsaw", "Mokotów", C.ELECTRICITY, "No electricity in my entire apartment building near Puławska street.", 15),
    ("Warsaw", "Mokotów", C.ELECTRICITY, "Power just went out completely, streetlights are dark too.", 22),
    ("Warsaw", "Mokotów", C.ELECTRICITY, "Blackout around Metro Wilanowska, traffic lights stopped working.", 35),
    ("Warsaw", "Mokotów", C.ELECTRICITY, "Lost all power in our block about 30 minutes ago, elevator is stuck.", 40),
    ("Warsaw", "Mokotów", C.ELECTRICITY, "Total outage on Niepodległości, Wi-Fi and power sockets are dead.", 48),
    ("Warsaw", "Mokotów", C.ELECTRICITY, "Shops on Racławicka closed, card terminals down because there is no power.", 55),

    # --- Warsaw / Wola — heating failure ---
    ("Warsaw", "Wola", C.HEATING, "My heating stopped working this morning and it is freezing inside.", 60),
    ("Warsaw", "Wola", C.HEATING, "All radiators in the flat are completely ice cold.", 75),
    ("Warsaw", "Wola", C.HEATING, "No warmth in the apartment near Rondo Daszyńskiego, temperature dropping fast.", 90),
    ("Warsaw", "Wola", C.HEATING, "Central heating cut off in our whole housing estate.", 110),
    ("Warsaw", "Wola", C.HEATING, "Hot water and heating both gone on Prosta, kids wearing jackets indoors.", 118),

    # --- Warsaw / Praga-Południe — water supply failure ---
    ("Warsaw", "Praga-Południe", C.WATER, "Zero water coming out of the taps on Grochowska.", 25),
    ("Warsaw", "Praga-Południe", C.WATER, "Water pressure dropped to nothing, looks like a main pipe burst.", 30),
    ("Warsaw", "Praga-Południe", C.WATER, "Brown muddy water from the faucet and now completely dry.", 50),
    ("Warsaw", "Praga-Południe", C.WATER, "No running water in Kamionek, neighbors say the same.", 55),
    ("Warsaw", "Praga-Południe", C.WATER, "Street flooded near Waszyngtona roundabout, water gushing from the asphalt.", 62),

    # --- Warsaw / Śródmieście — transport disruption ---
    ("Warsaw", "Śródmieście", C.TRANSPORT, "Trams on Marszałkowska are completely blocked, huge line of vehicles.", 10),
    ("Warsaw", "Śródmieście", C.TRANSPORT, "Tram overhead line snapped near Centrum, nothing is moving.", 18),
    ("Warsaw", "Śródmieście", C.TRANSPORT, "Public transit halted downtown, buses stuck in gridlock.", 28),
    ("Warsaw", "Śródmieście", C.TRANSPORT, "Trams 4, 15 and 18 not running through Świętokrzyska, people walking.", 33),

    # --- Warsaw / Bielany — safety (gas smell) ---
    ("Warsaw", "Bielany", C.SAFETY, "Strong smell of gas in the stairwell on Kasprowicza, fire brigade called.", 20),
    ("Warsaw", "Bielany", C.SAFETY, "Building evacuated near Słodowiec because of a suspected gas leak.", 27),
    ("Warsaw", "Bielany", C.SAFETY, "Police cordoned off the street, residents told to stay away due to gas.", 38),

    # =====================================================================
    # KRAKÓW
    # =====================================================================

    # --- Kraków / Stare Miasto — flooding after heavy rain ---
    ("Kraków", "Stare Miasto", C.WEATHER, "Flooded underpass after heavy rain, cars cannot pass.", 45),
    ("Kraków", "Stare Miasto", C.WEATHER, "Water pooling knee-deep near the main station tunnel.", 52),
    ("Kraków", "Stare Miasto", C.WEATHER, "Storm drains overflowing on Basztowa, sidewalks under water.", 58),
    ("Kraków", "Stare Miasto", C.WEATHER, "Torrential rain for an hour, Planty paths turned into streams.", 66),

    # --- Kraków / Nowa Huta — heating failure ---
    ("Kraków", "Nowa Huta", C.HEATING, "Radiators cold since last night in the blocks around Plac Centralny.", 95),
    ("Kraków", "Nowa Huta", C.HEATING, "Heat plant failure? No heating in all of Osiedle Szklane Domy.", 105),
    ("Kraków", "Nowa Huta", C.HEATING, "Our elderly neighbour is freezing, the heating has been off for hours.", 125),

    # --- Kraków / Podgórze — transport disruption ---
    ("Kraków", "Podgórze", C.TRANSPORT, "Tram derailed near Rondo Matecznego, all lines southbound stopped.", 12),
    ("Kraków", "Podgórze", C.TRANSPORT, "Kalwaryjska completely blocked, emergency services at the tram stop.", 19),
    ("Kraków", "Podgórze", C.TRANSPORT, "No trams to Łagiewniki, replacement buses are not here yet.", 31),

    # =====================================================================
    # WROCŁAW
    # =====================================================================

    # --- Wrocław / Krzyki — electricity outage ---
    ("Wrocław", "Krzyki", C.ELECTRICITY, "Power cut across Krzyki, the whole street is dark.", 8),
    ("Wrocław", "Krzyki", C.ELECTRICITY, "Electricity gone near Arena shopping centre, escalators stopped.", 14),
    ("Wrocław", "Krzyki", C.ELECTRICITY, "Blackout on Powstańców Śląskich, traffic police directing cars.", 21),
    ("Wrocław", "Krzyki", C.ELECTRICITY, "My fridge and router died at the same time, no power in the building.", 26),

    # --- Wrocław / Śródmieście — river level rising ---
    ("Wrocław", "Śródmieście", C.WEATHER, "Odra water level rising fast near Most Grunwaldzki.", 70),
    ("Wrocław", "Śródmieście", C.WEATHER, "Boulevards along the river already flooded, benches under water.", 80),
    ("Wrocław", "Śródmieście", C.WEATHER, "City workers placing sandbags along the embankment by Ostrów Tumski.", 88),

    # =====================================================================
    # GDAŃSK
    # =====================================================================

    # --- Gdańsk / Wrzeszcz — water contamination ---
    ("Gdańsk", "Wrzeszcz", C.WATER, "Tap water smells like chlorine and looks cloudy in Wrzeszcz.", 100),
    ("Gdańsk", "Wrzeszcz", C.WATER, "Got an SMS alert not to drink tap water, is it true for Grunwaldzka?", 108),
    ("Gdańsk", "Wrzeszcz", C.WATER, "Water from the faucet is yellowish, neighbours are buying bottled water.", 115),
    ("Gdańsk", "Wrzeszcz", C.WATER, "Shops near Galeria Bałtycka sold out of bottled water.", 130),

    # --- Gdańsk / Przymorze — storm damage ---
    ("Gdańsk", "Przymorze", C.WEATHER, "Storm ripped part of the roof off a building on Obrońców Wybrzeża.", 40),
    ("Gdańsk", "Przymorze", C.WEATHER, "Huge waves and wind, the beach entrance is closed off.", 47),
    ("Gdańsk", "Przymorze", C.WEATHER, "Fallen trees blocking the road near the falowiec, wind still very strong.", 53),

    # =====================================================================
    # POZNAŃ
    # =====================================================================

    # --- Poznań / Jeżyce — heating failure ---
    ("Poznań", "Jeżyce", C.HEATING, "No central heating on Dąbrowskiego since early morning.", 140),
    ("Poznań", "Jeżyce", C.HEATING, "Radiators stone cold in our tenement near Rynek Jeżycki.", 150),
    ("Poznań", "Jeżyce", C.HEATING, "Heating network failure reported, whole district is cold.", 160),

    # --- Poznań / Grunwald — safety (fire) ---
    ("Poznań", "Grunwald", C.SAFETY, "Thick black smoke coming from a warehouse near Bułgarska.", 5),
    ("Poznań", "Grunwald", C.SAFETY, "Big fire visible from the stadium, several fire trucks passing by.", 9),
    ("Poznań", "Grunwald", C.SAFETY, "Authorities asking residents of Grunwald to keep windows closed due to smoke.", 16),

    # =====================================================================
    # ŁÓDŹ
    # =====================================================================

    # --- Łódź / Bałuty — water main burst ---
    ("Łódź", "Bałuty", C.WATER, "Water main burst on Zgierska, the road is caving in.", 35),
    ("Łódź", "Bałuty", C.WATER, "No water in the taps on Bałuty, a fountain of water on the street.", 42),
    ("Łódź", "Bałuty", C.WATER, "Water company truck distributing drinking water near Bałucki Rynek.", 74),

    # =====================================================================
    # ISOLATED NOISE / SINGLETONS (should NOT cluster with the above)
    # =====================================================================
    ("Warsaw", "Mokotów", C.WEATHER, "Very strong wind gusts knocking over trash bins on the sidewalk.", 120),
    ("Warsaw", "Ursynów", C.SAFETY, "Large tree branch fell across the bike path near Kabaty forest.", 140),
    ("Warsaw", "Wola", C.OTHER, "Local pharmacy on Górczewska is open and has backup generator power.", 180),
    ("Warsaw", "Żoliborz", C.ELECTRICITY, "Flickering lights for 2 seconds, everything seems back to normal now.", 210),
    ("Warsaw", "Targówek", C.OTHER, "Community centre on Kondratowicza offering free hot tea and phone charging.", 95),
    ("Warsaw", "Wilanów", C.TRANSPORT, "Bus 116 running about 10 minutes late, nothing serious.", 65),
    ("Kraków", "Kazimierz", C.OTHER, "Lost dog found near Plac Nowy, brown labrador with a red collar.", 200),
    ("Kraków", "Bronowice", C.ELECTRICITY, "Single streetlight not working on Armii Krajowej.", 260),
    ("Wrocław", "Fabryczna", C.SAFETY, "Broken glass on the playground near Nowy Dwór, please be careful.", 190),
    ("Wrocław", "Psie Pole", C.OTHER, "Volunteers needed to help with sandbags, meeting point at the parish hall.", 85),
    ("Gdańsk", "Oliwa", C.TRANSPORT, "SKM train delayed at Oliwa station due to a signal fault.", 72),
    ("Gdańsk", "Śródmieście", C.WEATHER, "Thick fog over Motława, visibility under 50 metres.", 230),
    ("Poznań", "Stare Miasto", C.WATER, "Small leak from a hydrant near Stary Rynek.", 175),
    ("Poznań", "Nowe Miasto", C.OTHER, "Shelter at the sports hall on Rataje is open overnight.", 145),
    ("Łódź", "Widzew", C.HEATING, "One radiator in my flat makes noise but still works.", 300),
    ("Łódź", "Śródmieście", C.SAFETY, "Scaffolding swaying in the wind on Piotrkowska, area taped off.", 50),
]


def _validate(data):
    """Fail fast if seed data doesn't fit the Post model constraints."""
    valid_categories = set(C.values)
    desc_max_len = Post._meta.get_field("description").max_length
    for i, (city, district, category, description, minutes_ago) in enumerate(data):
        if category not in valid_categories:
            raise CommandError(f"Row {i}: invalid category {category!r}")
        if len(description) > desc_max_len:
            raise CommandError(f"Row {i}: description exceeds {desc_max_len} chars")
        if minutes_ago < 0:
            raise CommandError(f"Row {i}: minutes_ago must be >= 0")


def _resolve_location(city_name: str, area_name: str):
    """Find or create City and Area records matching the seed names."""
    norm_city = normalize_text(city_name)
    norm_city = CITY_SEARCH_ALIASES.get(norm_city, norm_city)
    city = City.objects.filter(normalized_name=norm_city).first()
    if city is None:
        display_name = "Warszawa" if norm_city == "warszawa" else city_name
        city = City.objects.create(
            name=display_name,
            teryt_id=f"S-C-{norm_city[:16]}",
            voivodeship="",
        )

    area = None
    if area_name:
        norm_area = normalize_text(area_name)
        area = Area.objects.filter(city=city, normalized_name=norm_area).first()
        if area is None:
            area = Area.objects.create(
                name=area_name,
                city=city,
                source=Area.Source.TERYT,
                source_id="",
                is_verified=True,
            )
    return city, area


class Command(BaseCommand):
    help = "Seeds the database with realistic crisis reports for testing clustering & Groq."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete existing Post records before seeding.",
        )
        parser.add_argument(
            "--seed",
            type=int,
            default=None,
            help="Random seed for reproducible timestamps.",
        )
        parser.add_argument(
            "--jitter",
            type=int,
            default=5,
            help="Max random extra minutes added to each post's age (default: 5).",
        )

    def handle(self, *args, **options):
        _validate(SEED_DATA)

        rng = random.Random(options["seed"])
        jitter = max(0, options["jitter"])

        with transaction.atomic():
            if options["clear"]:
                deleted, _ = Post.objects.all().delete()
                self.stdout.write(self.style.WARNING(f"Deleted {deleted} existing posts."))

            location_cache = {}
            posts = []
            for city_name, district_name, category, description, _ in SEED_DATA:
                key = (city_name, district_name)
                if key not in location_cache:
                    location_cache[key] = _resolve_location(city_name, district_name)
                city_obj, area_obj = location_cache[key]
                posts.append(
                    Post(
                        city=city_obj,
                        area=area_obj,
                        category=category,
                        description=description,
                    )
                )
            # auto_now_add overrides created_at on insert, so insert first...
            posts = Post.objects.bulk_create(posts)

            # ...then backdate via bulk_update (which bypasses auto_now_add).
            now = timezone.now()
            for post, row in zip(posts, SEED_DATA):
                minutes_ago = row[4]
                post.created_at = now - timedelta(
                    minutes=minutes_ago + rng.randint(0, jitter),
                    seconds=rng.randint(0, 59),
                )
            Post.objects.bulk_update(posts, ["created_at"])

        cities = sorted({row[0] for row in SEED_DATA})
        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded {len(posts)} crisis posts across {len(cities)} cities: "
                f"{', '.join(cities)}."
            )
        )
