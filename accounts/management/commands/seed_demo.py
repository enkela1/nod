"""
Fills the database with demo data: about 100 people, 15 Munich communities, activities and chats.

    python manage.py seed_demo            # first time
    python manage.py seed_demo --reset    # delete the demo data and create it again (e.g. after rehearsing)

Every demo person has an email ending in @demo.nod and the password "demo1234".
Log in as "lena@demo.nod" for the live demo.

The data is the same every time (fixed random seed), so everyone on the team gets the same people,
communities and activities. Only things created by this script are deleted by --reset.
"""

import random
from datetime import date, datetime, time, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from faker import Faker

from accounts.models import ONBOARDING_COMPLETE, Gender, Tag, TagType, User
from activities.models import Activity, ActivityParticipant
from chat.models import Chat, Message
from chat.services import create_chat_for
from communities.models import Community, CommunityMember

DEMO_EMAIL_DOMAIN = "demo.nod"
PASSWORD = "demo1234"
NUMBER_OF_EXTRA_PEOPLE = 90  # on top of the 9 named people below

MEETING_POINTS = {
    "Schwabing": ("Münchner Freiheit 1", 48.1612, 11.5865),
    "Maxvorstadt": ("Königsplatz 1", 48.1458, 11.5656),
    "Glockenbachviertel": ("Reichenbachbrücke, west end", 48.1269, 11.5781),
    "Haidhausen": ("Wiener Platz 1", 48.1339, 11.5974),
    "Sendling": ("Harras, station entrance", 48.1175, 11.5364),
    "Neuhausen": ("Rotkreuzplatz 1", 48.1528, 11.5332),
    "Au": ("Mariahilfplatz 1", 48.1249, 11.5837),
    "Giesing": ("Tegernseer Platz 1", 48.1152, 11.5804),
    "Bogenhausen": ("Prinzregentenplatz 1", 48.1393, 11.6073),
    "Westend": ("Schwanthalerhöhe, station entrance", 48.1335, 11.5419),
    "Altstadt": ("Marienplatz 1", 48.1372, 11.5756),
    "Lehel": ("St.-Anna-Platz 1", 48.1402, 11.5894),
}
AREAS = list(MEETING_POINTS)

SUNDAY_TEXTS = {
    "Running": "A long run along the Isar and a big breakfast afterwards.",
    "Hiking": "Taking the train to the Alps for a hike.",
    "Climbing": "Bouldering with friends and pizza after.",
    "Cycling": "Cycling to one of the lakes around Munich.",
    "Yoga": "Morning yoga, then a slow day in the park.",
    "Gym & fitness": "Gym in the morning, then meal prep and a series.",
    "Cooking": "Cooking something new with friends.",
    "Eating out": "Trying a new restaurant I found on a walk.",
    "Coffee & brunch": "A long brunch in a café I haven't tried yet.",
    "Bars": "A relaxed evening in a cosy bar.",
    "Music & concerts": "A concert or a jam session in the evening.",
    "Art & museums": "Pinakothek in the morning, coffee in Maxvorstadt after.",
    "Movies & theater": "An afternoon film at the cinema and talking about it after.",
    "Reading": "A book in the Englischer Garten when the weather is good.",
    "Language exchange": "Practising German over coffee with new people.",
    "Nightlife": "Sleeping in after a night out.",
    "Board games": "Board games and snacks with a small community.",
    "Video games": "Gaming with friends and ordering food.",
}

LOOKING_FOR_TEXTS = [
    "People to do things with on weekends.",
    "Friends who are also new to Munich.",
    "A regular community for my hobbies.",
    "Someone to practise German with.",
    "People who like being outdoors.",
    "A few good friends, not a huge community.",
    "People to explore the city with.",
]

BIO_TEXTS = [
    "Moved to Munich {when} for {why}. Still finding my favourite places.",
    "New in Munich since {when}. Here for {why} and keen to meet people.",
    "Came to Munich {when} for {why}. Always up for trying something new.",
]

# The people from the Figma screens. Lena is the demo account.
CAST = [
    # email prefix, name, age, gender, area, city context, interests, personality
    ("lena", "Lena", 24, Gender.WOMAN, "Schwabing", ["Exchange student"],
     ["Running", "Coffee & brunch", "Language exchange", "Hiking", "Board games", "Climbing"],
     ["Curious", "Outgoing", "Spontaneous"]),
    ("anna", "Anna", 26, Gender.WOMAN, "Maxvorstadt", ["Working remotely"],
     ["Running", "Hiking", "Coffee & brunch"], ["Energetic", "Positive", "Organised"]),
    ("mia", "Mia", 23, Gender.WOMAN, "Haidhausen", ["Studying here"],
     ["Board games", "Language exchange", "Movies & theater"], ["Funny", "Curious"]),
    ("tom", "Tom", 28, Gender.MAN, "Giesing", ["Studying remotely"],
     ["Running", "Board games", "Video games"], ["Chill", "Good listener"]),
    ("sofia", "Sofia", 24, Gender.WOMAN, "Glockenbachviertel", ["Exchange student"],
     ["Coffee & brunch", "Language exchange", "Hiking"], ["Outgoing", "Positive"]),
    ("mateo", "Mateo", 27, Gender.MAN, "Sendling", ["Working on site"],
     ["Climbing", "Board games", "Cycling"], ["Adventurous", "Calm"]),
    ("aiko", "Aiko", 25, Gender.WOMAN, "Neuhausen", ["Expat"],
     ["Art & museums", "Coffee & brunch", "Board games"], ["Thoughtful", "Creative"]),
    ("sophie", "Sophie", 26, Gender.WOMAN, "Au", ["Working remotely"],
     ["Movies & theater", "Music & concerts", "Eating out"], ["Funny", "Outgoing"]),
    ("jonas", "Jonas", 27, Gender.MAN, "Westend", ["Working on site"],
     ["Running", "Cycling", "Gym & fitness"], ["Energetic", "Organised"]),
]

COMMUNITIES = [
    # name, admin key (None = random person), area, interests, max members, description
    ("Isar Morning Runners", "jonas", "Glockenbachviertel", ["Running"], 40,
     "Easy runs every Tuesday at 7:00 from Reichenbachbrücke. All paces welcome, coffee after if you have time."),
    ("Sunday Brunch Club", "lena", "Schwabing", ["Coffee & brunch", "Eating out"], 15,
     "Brunch somewhere new every Sunday at 11, usually in Schwabing or Maxvorstadt. Perfect if you just moved here."),
    ("Weekend Hikers Munich", "anna", "Altstadt", ["Hiking"], 30,
     "We hike in the Alps every other Saturday, usually around Tegernsee and Schliersee. We take the train from Hbf."),
    ("Boulder Buddies", "mateo", "Sendling", ["Climbing"], 25,
     "Bouldering after work on Wednesdays and Sundays. Beginners welcome, we share tips and shoes."),
    ("Language Café München", "sofia", "Maxvorstadt", ["Language exchange", "Coffee & brunch"], 50,
     "Practise German, English or Spanish over coffee every Thursday evening. All levels welcome."),
    ("Board Game Nights", "mia", "Haidhausen", ["Board games"], 20,
     "Board games every Friday in a café in Haidhausen. Bring a game or just come and learn one."),
    ("Munich Museum Hoppers", "aiko", "Maxvorstadt", ["Art & museums"], 20,
     "Once a month we visit a museum or gallery together, usually on a Sunday. Pinakotheken, Lenbachhaus and more."),
    ("Isar Cycling Crew", None, "Au", ["Cycling"], 30,
     "Relaxed rides to the lakes around Munich on Saturdays. Starnberger See, Ammersee, Wörthsee."),
    ("Cinema Club Munich", "sophie", "Au", ["Movies & theater"], 25,
     "We watch a film together every two weeks, often in English at the Museum Lichtspiele, and talk about it after."),
    ("Yoga in the Park", None, "Lehel", ["Yoga"], 25,
     "Free yoga in the Englischer Garten on Saturday mornings when the weather is good. Bring a mat."),
    ("Home Cooking Swap", None, "Neuhausen", ["Cooking"], 12,
     "Every month someone hosts and we cook dishes from our home countries together."),
    ("Indie Music Lovers", None, "Glockenbachviertel", ["Music & concerts", "Bars"], 30,
     "We go to small concerts and open mic nights around Munich. Usually one event a week."),
    ("Book Club Englischer Garten", None, "Schwabing", ["Reading"], 15,
     "One book a month, in English. We meet on the last Sunday of the month, in the park or a café."),
    ("Gym Partners Munich", None, "Bogenhausen", ["Gym & fitness"], 20,
     "Find a training partner, share plans and keep each other motivated. We often train at the Olympiapark."),
    ("Expats Night Out", None, "Altstadt", ["Nightlife", "Bars"], 60,
     "A different bar or club every Friday. Easy way to meet people if you just arrived in Munich."),
]

# Activities for the rest of the town: interest -> list of (title, description).
ACTIVITY_IDEAS = {
    "Running": [("Evening run in the Englischer Garten", "Easy 6 km loop at a chatty pace. We meet at the Chinesischer Turm."),
                ("Olympiapark hill repeats", "A short but tough session on the Olympiaberg. Stretching and a drink after.")],
    "Hiking": [("Hike to the Herzogstand", "Train from Hbf at 8, about 4 hours of walking with great views of the lakes."),
               ("Easy walk around the Tegernsee", "Flat walk around the lake, lunch at the Bräustüberl.")],
    "Climbing": [("Bouldering at the Einstein Boulderhalle", "Bouldering in the evening, all levels. Food together after."),
                 ("Climbing at the DAV Thalkirchen", "Top rope session, you need to know how to belay.")],
    "Cycling": [("Bike ride to the Ammersee", "About 50 km, relaxed pace, swim if it's warm enough."),
                ("City bike tour along the Isar", "Slow ride with stops at a few beer gardens.")],
    "Yoga": [("Sunrise yoga at the Isar", "45 minutes of gentle yoga by the river. Bring a mat and a jacket.")],
    "Gym & fitness": [("Outdoor workout at the Olympiapark", "Bodyweight circuit for all levels, about an hour.")],
    "Cooking": [("Make dumplings together", "I'll show you how to make dumplings, we eat them together after.")],
    "Eating out": [("Ramen night in Maxvorstadt", "Trying a new ramen place, then a walk if the weather is nice."),
                   ("Dinner at the Viktualienmarkt", "Picking food at the stalls and eating together.")],
    "Coffee & brunch": [("Brunch at a café in Haidhausen", "Long brunch, everyone pays for themselves. Come hungry!"),
                        ("Coffee walk through Glockenbach", "Picking up coffee and walking along the Isar.")],
    "Bars": [("Drinks at a cocktail bar in Glockenbach", "A relaxed evening, nothing too wild.")],
    "Music & concerts": [("Jazz night at the Unterfahrt", "Live jazz in Haidhausen, tickets at the door."),
                         ("Open mic at a bar in Giesing", "Come to listen or play a song.")],
    "Art & museums": [("Pinakothek der Moderne visit", "Sunday entry is only 1 euro. Coffee after."),
                      ("Street art walk in Schlachthof", "Short walk looking at murals around the Schlachthofviertel.")],
    "Movies & theater": [("English film at the Museum Lichtspiele", "Watching a film in English and talking about it after."),
                         ("Open-air cinema at the Königsplatz", "Bring a blanket, we sit together.")],
    "Reading": [("Silent reading in the park", "Bring a book, read together for an hour, then chat.")],
    "Language exchange": [("German–English tandem", "30 minutes German, 30 minutes English, over coffee."),
                          ("Spanish conversation evening", "Practise Spanish with native speakers in a café.")],
    "Nightlife": [("Techno night at the Blitz", "Meeting at a bar before and going together.")],
    "Board games": [("Catan evening", "Two tables of Catan, beginners welcome."),
                    ("Board games café in Maxvorstadt", "Playing whatever the café has, snacks included.")],
    "Video games": [("Mario Kart tournament", "Small tournament at my place, bring your own controller if you have one.")],
}

CHAT_LINES = [
    "Hi everyone! Looking forward to it 😊",
    "Hey! Is anyone else new to Munich?",
    "Hi! I just moved here two weeks ago.",
    "Should we meet a few minutes early?",
    "Sounds great, see you there!",
    "Does anyone want to grab food after?",
    "I'll be wearing a green jacket so you can find me.",
    "Running a bit late, start without me!",
    "That was so much fun, let's do it again!",
    "Can I bring a friend next time?",
    "Thanks for organising this!",
    "What's the weather looking like?",
]


def at(days_from_now, hour, minute=0):
    """A time-zone aware date a number of days from today, at a fixed time."""
    day = timezone.localdate() + timedelta(days=days_from_now)
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


def next_weekday(weekday, hour, min_days=2):
    """The next given weekday (Mon=0 … Sun=6) at least min_days away, so it's still upcoming on demo day."""
    days = min_days
    while (timezone.localdate() + timedelta(days=days)).weekday() != weekday:
        days += 1
    return at(days, hour)


def birthdate_for_age(age):
    today = date.today()
    return date(today.year - age, random.randint(1, 12), random.randint(1, 28))


class Command(BaseCommand):
    help = "Fill the database with demo people, communities, activities and chats (log in as lena@demo.nod / demo1234)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the existing demo data first.")
        parser.add_argument("--skip-embeddings", action="store_true",
                            help="Don't compute embeddings at the end (Discover stays empty until you run reembed).")

    def handle(self, *args, **options):
        random.seed(42)
        Faker.seed(42)
        self.fake = Faker("de_DE")

        demo_users = User.objects.filter(email__endswith="@" + DEMO_EMAIL_DOMAIN)
        if demo_users.exists():
            if not options["reset"]:
                raise CommandError("Demo data already exists. Run: python manage.py seed_demo --reset")
            count = demo_users.count()
            with transaction.atomic():
                Activity.objects.filter(created_by__in=demo_users).delete()
                Community.objects.filter(created_by__in=demo_users).delete()
                demo_users.delete()
            self.stdout.write(f"Deleted {count} demo people and everything they created.")

        self.load_tags()

        with transaction.atomic():
            self.people = {}
            self.create_cast()
            self.create_extra_people()
            self.create_communities()
            self.create_town_activities()
            self.create_community_activities()
            self.create_demo_setup()

        self.stdout.write(self.style.SUCCESS(
            f"Created {User.objects.filter(email__endswith='@' + DEMO_EMAIL_DOMAIN).count()} people, "
            f"{Community.objects.filter(created_by__email__endswith='@' + DEMO_EMAIL_DOMAIN).count()} communities, "
            f"{Activity.objects.filter(created_by__email__endswith='@' + DEMO_EMAIL_DOMAIN).count()} activities and "
            f"{Message.objects.filter(sender__email__endswith='@' + DEMO_EMAIL_DOMAIN).count()} messages."
        ))

        if options["skip_embeddings"]:
            self.stdout.write("Skipped embeddings. Run 'python manage.py reembed' before opening Discover.")
        else:
            self.stdout.write("Computing embeddings for the ranking (the first time downloads the model)...")
            call_command("reembed")

        self.stdout.write(self.style.SUCCESS(f"Done! Log in as {self.lena.email} / {PASSWORD}"))

    # ------------------------------------------------------------------ tags

    def load_tags(self):
        self.tags = {tag.name: tag for tag in Tag.objects.all()}
        self.tags_by_type = {
            tag_type: [tag for tag in self.tags.values() if tag.type == tag_type] for tag_type in TagType.values
        }
        if not self.tags_by_type[TagType.INTEREST]:
            raise CommandError("No tags found. Run 'python manage.py migrate' first.")

    def tag_list(self, names):
        # skips names that don't exist, so a renamed tag doesn't crash the script
        return [self.tags[name] for name in names if name in self.tags]

    # ---------------------------------------------------------------- people

    def make_person(self, key, name, age, gender, area, city, interests, personality):
        main_interest = interests[0]
        user = User.objects.create_user(
            email=f"{key}@{DEMO_EMAIL_DOMAIN}",
            password=PASSWORD,
            name=name,
            birthdate=birthdate_for_age(age),
            gender=gender,
            onboarding_progress=ONBOARDING_COMPLETE,
            bio=random.choice(BIO_TEXTS).format(
                when=random.choice(["last month", "in September", "this autumn", "a few weeks ago"]),
                why=city[0].lower() if city else "work",
            ),
            min_age_pref=max(18, age - 4),
            max_age_pref=age + 6,
        )
        user.profile_answers.create(prompt="sunday", answer=SUNDAY_TEXTS.get(main_interest, "Exploring a new part of Munich."))
        user.profile_answers.create(prompt="looking_for", answer=random.choice(LOOKING_FOR_TEXTS))
        user.tags.set(self.tag_list(city + interests + personality))
        user.area = area  # not saved, only used below to place their activities
        user.interest_names = set(interests)  # remembered so we don't ask the database again and again
        self.people[key] = user
        return user

    def create_cast(self):
        for person in CAST:
            self.make_person(*person)
        self.lena = self.people["lena"]

    def create_extra_people(self):
        interest_names = [tag.name for tag in self.tags_by_type[TagType.INTEREST]]
        city_names = [tag.name for tag in self.tags_by_type[TagType.CITY_CONTEXT] if tag.name != "Other"]
        trait_names = [tag.name for tag in self.tags_by_type[TagType.PERSONALITY_TRAIT]]

        for i in range(NUMBER_OF_EXTRA_PEOPLE):
            gender = random.choice([Gender.WOMAN, Gender.MAN, Gender.WOMAN, Gender.MAN, Gender.NON_BINARY])
            if gender == Gender.WOMAN:
                first = self.fake.first_name_female()
            elif gender == Gender.MAN:
                first = self.fake.first_name_male()
            else:
                first = self.fake.first_name()
            self.make_person(
                key=f"{slugify(first)}{i + 1}",
                name=first,
                age=random.randint(20, 34),
                gender=gender,
                area=random.choice(AREAS),
                city=random.sample(city_names, 1),
                interests=random.sample(interest_names, random.randint(3, 6)),  # limit is 7
                personality=random.sample(trait_names, random.randint(2, 4)),  # limit is 5
            )

    def people_who_like(self, interest_name, exclude=()):
        fans = [p for p in self.people.values() if interest_name in p.interest_names and p not in exclude]
        # fall back to anyone, so a rare interest never leaves a community or activity empty
        return fans or [p for p in self.people.values() if p not in exclude]

    # ---------------------------------------------------------------- communities

    def add_member(self, community, user, role=CommunityMember.Role.MEMBER):
        CommunityMember.objects.get_or_create(
            community=community, user=user,
            defaults={"role": role, "status": CommunityMember.Status.ACCEPTED, "joined_at": timezone.now()},
        )

    def create_communities(self):
        self.communities = {}
        for name, admin_key, area, interests, max_members, description in COMMUNITIES:
            fans = self.people_who_like(interests[0], exclude=[self.lena])
            admin = self.people[admin_key] if admin_key else random.choice(fans)
            community = Community.objects.create(
                name=name, created_by=admin, description=description[:500],
                max_members=max_members, usual_location=area,
            )
            community.tags.set(self.tag_list(interests))
            self.add_member(community, admin, role=CommunityMember.Role.ADMIN)

            # Lena's own community stays small, like a community someone just started
            size = 3 if admin == self.lena else random.randint(6, min(18, max_members - 2))
            candidates = [p for p in fans if p != admin]
            for member in random.sample(candidates, min(size, len(candidates))):
                self.add_member(community, member)

            chat = create_chat_for(community=community)
            self.write_messages(chat, list(community.accepted_members().values_list("user", flat=True)), count=6)
            self.communities[name] = community

        # Lena is a member of the runners' community, which has a lively chat
        runners = self.communities["Isar Morning Runners"]
        self.add_member(runners, self.lena)
        jonas = self.people["jonas"]
        self.write_messages(Chat.objects.get(community=runners), [jonas.pk, self.lena.pk, jonas.pk, self.lena.pk],
                            lines=["Welcome Lena! 👋", "Thanks! Excited to join on Tuesday.",
                                   "We meet at the bridge at 7:00 sharp 🏃‍♀️", "Perfect, see you there!"])

    # ------------------------------------------------------------ activities

    def make_activity(self, host, title, description, interests, when, area, capacity,
                      join_mode=Activity.JoinMode.ASK, community=None):
        address, latitude, longitude = MEETING_POINTS[area]
        activity = Activity.objects.create(
            created_by=host, community=community, title=title[:80], description=description[:200], starts_at=when,
            ends_at=when + timedelta(hours=2), address=address, latitude=latitude, longitude=longitude,
            area=area, capacity=capacity,
            join_mode=Activity.JoinMode.MEMBERS if community else join_mode,
        )
        activity.tags.set(self.tag_list(interests))
        return activity  # its chat is created automatically by chat/signals.py

    def fill(self, activity, candidates, going=0, waiting=0):
        """Adds people who are going (accepted) and waiting (requested), never more than the free spots."""
        if activity.capacity is not None:
            going = min(going, activity.spots_left())
        hosts = list(activity.hosts().values_list("user_id", flat=True))
        candidates = [c for c in candidates if c.pk not in hosts and c != self.lena]
        random.shuffle(candidates)
        for person in candidates[:going]:
            ActivityParticipant.objects.create(activity=activity, user=person, status=ActivityParticipant.Status.ACCEPTED,
                                               responded_at=timezone.now())
        if activity.join_mode == Activity.JoinMode.ASK:
            for person in candidates[going:going + waiting]:
                ActivityParticipant.objects.create(activity=activity, user=person, note=random.choice(
                    ["Hi! I'm new here and would love to join.", "Sounds fun, count me in if there's space!", ""]))
        chat = Chat.objects.get(activity=activity)
        talkers = hosts + [p.pk for p in candidates[:going]]
        self.write_messages(chat, talkers, count=random.randint(0, 4))

    def create_town_activities(self):
        """Activities by random people, spread over the next two weeks."""
        for interest, ideas in ACTIVITY_IDEAS.items():
            for title, description in ideas:
                fans = self.people_who_like(interest, exclude=[self.lena])
                if not fans:
                    continue
                host = random.choice(fans)
                capacity = random.choice([3, 4, 4, 5, 6, 8])
                activity = self.make_activity(
                    host, title, description, [interest],
                    when=at(random.randint(2, 14), random.choice([9, 10, 11, 14, 17, 18, 19])),
                    area=getattr(host, "area", random.choice(AREAS)), capacity=capacity,
                    join_mode=random.choice([Activity.JoinMode.ASK, Activity.JoinMode.ASK, Activity.JoinMode.OPEN]),
                )
                self.fill(activity, self.people_who_like(interest), going=random.randint(0, capacity - 2),
                          waiting=random.randint(0, 2))

    def create_community_activities(self):
        """One upcoming activity in most communities. Only the admin creates them; members join straight away."""
        plans = {
            "Isar Morning Runners": ("Thursday intervals", "Intervals at the Isar, 6 x 800 m. All paces welcome.", 3, 7),
            "Weekend Hikers Munich": ("Hike to Tegernsee", "Train from Hbf at 8:00, about 15 km. Bring lunch.", 5, 8),
            "Boulder Buddies": ("Sunday bouldering session", "Two hours at Boulderwelt West, then food.", 6, 15),
            "Language Café München": ("Thursday Language Café", "German, English and Spanish tables. Come for an hour or three.", 4, 19),
            "Board Game Nights": ("Friday games night", "New games this week: Wingspan and Codenames.", 5, 19),
            "Munich Museum Hoppers": ("Lenbachhaus visit", "Blue Rider collection, then coffee nearby.", 7, 14),
            "Isar Cycling Crew": ("Ride to the Starnberger See", "About 60 km in total. Relaxed pace, swim stop.", 6, 10),
            "Cinema Club Munich": ("Film night at the Museum Lichtspiele", "We pick the film together in the chat.", 3, 20),
        }
        for community_name, (title, description, days, hour) in plans.items():
            community = self.communities[community_name]
            admin = community.created_by
            activity = self.make_activity(
                admin, title, description, [t.name for t in community.tags.all()], at(days, hour),
                area=community.usual_location, capacity=random.randint(8, 15), community=community,
            )
            members = [m.user for m in community.accepted_members().select_related("user")]
            self.fill(activity, members, going=random.randint(2, 6))

    # ------------------------------------------------------- the demo setup

    def create_demo_setup(self):
        p = self.people
        lena = self.lena

        # 1. To join live with "Ask to join" (host accepts later)
        run = self.make_activity(
            p["anna"], "Run with Anna",
            "Easy 5–8 km along the Isar on Saturday morning, relaxed pace. Coffee afterwards if anyone is up for it. Beginners welcome!",
            ["Running", "Coffee & brunch"], next_weekday(5, 9), "Maxvorstadt", capacity=5,
        )
        self.fill(run, [p["tom"], p["sofia"]], going=2)  # 3 of 5 spots taken, 2 left

        # 2. To join live with "Join" (in straight away, then say hi in the chat)
        coffee = self.make_activity(
            p["sofia"], "Coffee meetup for newcomers",
            "New in Munich? Let's grab coffee in Glockenbach and swap tips about the city. German and English both welcome!",
            ["Coffee & brunch", "Language exchange"], at(3, 16), "Glockenbachviertel", capacity=6,
            join_mode=Activity.JoinMode.OPEN,
        )
        self.fill(coffee, [p["aiko"], p["mia"]], going=2)

        # 3. Something Lena is already going to (shows in Plans and Chats)
        boulder = self.make_activity(
            p["mateo"], "Bouldering at Boulderwelt Ost",
            "After-work bouldering, all levels. I can show beginners the basics.",
            ["Climbing"], at(4, 18), "Sendling", capacity=4,
        )
        ActivityParticipant.objects.create(activity=boulder, user=lena, status=ActivityParticipant.Status.ACCEPTED,
                                           note="Hi Mateo! I've only bouldered twice, is that ok?",
                                           responded_at=timezone.now())
        self.write_messages(Chat.objects.get(activity=boulder), [p["mateo"].pk, lena.pk],
                            lines=["Welcome Lena! Beginners are totally fine 🙂", "Hi! Great, see you on Thursday!"])

        # 4. Lena hosts an activity: Mia and Tom are waiting for her answer (accept live)
        games = self.make_activity(
            lena, "Board games night",
            "Catan and Codenames at my place in Schwabing. Snacks are on me, bring a drink!",
            ["Board games"], at(5, 19), "Schwabing", capacity=5,
        )
        ActivityParticipant.objects.create(activity=games, user=p["aiko"], status=ActivityParticipant.Status.ACCEPTED,
                                           responded_at=timezone.now())
        ActivityParticipant.objects.create(activity=games, user=p["mia"],
                                           note="Hi Lena! I love Codenames and I'm also new in Munich 😊")
        ActivityParticipant.objects.create(activity=games, user=p["tom"],
                                           note="Board games are my favourite, would love to join!")
        self.write_messages(Chat.objects.get(activity=games), [lena.pk, p["aiko"].pk],
                            lines=["Hi Aiko, welcome! 🎲", "Hi Lena! Can't wait, I'll bring chips."])

        # 5. Lena's own community (Sunday Brunch Club) gets a brunch so the admin view isn't empty
        brunch_community = self.communities["Sunday Brunch Club"]
        brunch = self.make_activity(
            lena, "Brunch in Schwabing", "Brunch at a new café in Schwabing. Everyone pays for themselves, come hungry!",
            ["Coffee & brunch"], next_weekday(6, 11), "Schwabing", capacity=6, community=brunch_community,
        )
        members = [m.user for m in brunch_community.accepted_members().select_related("user") if m.user != lena]
        self.fill(brunch, members, going=2)

    # -------------------------------------------------------------- messages

    def write_messages(self, chat, sender_ids, count=0, lines=None):
        """Adds messages to a chat. Gives them times a few minutes apart so they show in order."""
        if not sender_ids:
            return
        lines = lines or random.sample(CHAT_LINES, min(count, len(CHAT_LINES)))
        last = Message.objects.filter(chat=chat).order_by("-created_at").first()
        start = last.created_at if last else timezone.now() - timedelta(days=random.randint(1, 5))
        for i, body in enumerate(lines):
            message = Message.objects.create(chat=chat, sender_id=sender_ids[i % len(sender_ids)], body=body)
            Message.objects.filter(pk=message.pk).update(created_at=start + timedelta(minutes=7 * (i + 1)))
