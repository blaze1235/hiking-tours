"""Seed example tours, clients and tracking links for local testing.

    python -m scripts.seed

Idempotent: tours are matched by name, clients by telegram_id.
"""
import asyncio
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select

from app.db import SessionLocal
from app.models import (
    Booking,
    Client,
    ClientStatus,
    Difficulty,
    Interaction,
    InteractionType,
    MeetingPoint,
    PaymentStatus,
    Tour,
    TourStatus,
    TrackingLink,
)

TODAY = date.today()

TOURS = [
    dict(
        name="Chimgan Ridge Day Hike",
        route_description=(
            "Beldersay chairlift up, ridge traverse to the Chimgan saddle, descent through the "
            "juniper forest. 14 km, about 700 m of climbing, 6–7 hours on the trail."
        ),
        start_date=TODAY + timedelta(days=12),
        end_date=TODAY + timedelta(days=12),
        capacity=20,
        price=Decimal("450000"),
        difficulty=Difficulty.moderate,
        status=TourStatus.open,
        meeting_point_name="Alay Bazaar",
        what_to_bring=(
            "Trail shoes or boots, 2 L water, packed lunch, windbreaker, sun hat, sunscreen, "
            "power bank. Trekking poles if you have them."
        ),
    ),
    dict(
        name="Urungach Jade Lakes Weekend",
        route_description=(
            "Two days in the Ugam-Chatkal park. Day one: drive to Nanay, hike to the lower jade "
            "lake, camp by the water. Day two: upper lake and back. 22 km total, tents provided."
        ),
        start_date=TODAY + timedelta(days=26),
        end_date=TODAY + timedelta(days=27),
        capacity=14,
        price=Decimal("890000"),
        difficulty=Difficulty.hard,
        status=TourStatus.open,
        meeting_point_name="Turkiston stadium",
        what_to_bring=(
            "Sleeping bag (0 °C comfort), headlamp, 3 L water capacity, warm layer for the night, "
            "swimwear, passport for the border-zone checkpoint."
        ),
    ),
    dict(
        name="Gulkam Canyon Easy Walk",
        route_description=(
            "A gentle river-canyon walk with waterfalls and shallow crossings. 8 km, 4 hours, "
            "good for first-timers and families with older kids."
        ),
        start_date=TODAY + timedelta(days=5),
        end_date=TODAY + timedelta(days=5),
        capacity=25,
        price=Decimal("320000"),
        difficulty=Difficulty.easy,
        status=TourStatus.open,
        meeting_point_name="Buyuk Ipak Yoli metro",
        what_to_bring="Shoes that can get wet, spare socks, 1.5 L water, snacks, towel.",
    ),
]

CLIENTS = [
    dict(telegram_id=900000001, full_name="Aziza Karimova", phone="+998901112233",
         username="aziza_k", source="instagram_bio", status=ClientStatus.booked),
    dict(telegram_id=900000002, full_name="Sardor Yusupov", phone="+998902223344",
         username="sardor_y", source="reel_gulistan", status=ClientStatus.booked),
    dict(telegram_id=900000003, full_name="Nilufar Rashidova", phone="+998903334455",
         username="nilufar_r", source="story_oct", status=ClientStatus.contacted),
    dict(telegram_id=900000004, full_name="Jasur Tursunov", phone="+998904445566",
         username="jasur_t", source="instagram_bio", status=ClientStatus.new),
    dict(telegram_id=900000005, full_name="Kamila Abdullaeva", phone="+998905556677",
         username="kamila_a", source="friend_referral", status=ClientStatus.repeat),
]

MEETING_POINTS = [
    ("Alay Bazaar", "Tashkent, Alay Bazaar parking, Amir Temur ko'chasi",
     "Minibus leaves 15 minutes after the meeting time — do not be late."),
    ("Turkiston stadium", "Tashkent, Turkiston stadium main entrance", None),
    ("Buyuk Ipak Yoli metro", "Tashkent, Buyuk Ipak Yoli metro, street exit by the kiosks", None),
]

LINKS = [
    ("instagram_bio", "Permanent link in the Instagram profile bio"),
    ("story_oct", "October story series"),
    ("reel_gulistan", "Gulkam canyon reel"),
]


async def main() -> None:
    async with SessionLocal() as session:
        points: dict[str, MeetingPoint] = {}
        for name, address, notes in MEETING_POINTS:
            point = await session.scalar(select(MeetingPoint).where(MeetingPoint.name == name))
            if point is None:
                point = MeetingPoint(name=name, address=address, notes=notes)
                session.add(point)
            points[name] = point
        await session.flush()

        tours: dict[str, Tour] = {}
        for spec in TOURS:
            spec = dict(spec)
            point_name = spec.pop("meeting_point_name", None)
            tour = await session.scalar(select(Tour).where(Tour.name == spec["name"]))
            if tour is None:
                tour = Tour(**spec)
                if point_name:
                    tour.meeting_point_id = points[point_name].id
                session.add(tour)
            tours[spec["name"]] = tour

        clients: dict[int, Client] = {}
        for spec in CLIENTS:
            client = await session.scalar(
                select(Client).where(Client.telegram_id == spec["telegram_id"])
            )
            if client is None:
                client = Client(**spec)
                session.add(client)
            clients[spec["telegram_id"]] = client

        for label, note in LINKS:
            if await session.scalar(select(TrackingLink).where(TrackingLink.label == label)):
                continue
            session.add(TrackingLink(label=label, note=note))

        await session.flush()

        bookings = [
            (900000001, "Chimgan Ridge Day Hike", PaymentStatus.paid, Decimal("450000")),
            (900000002, "Chimgan Ridge Day Hike", PaymentStatus.deposit, Decimal("200000")),
            (900000005, "Urungach Jade Lakes Weekend", PaymentStatus.paid, Decimal("890000")),
        ]
        for telegram_id, tour_name, payment, amount in bookings:
            client, tour = clients[telegram_id], tours[tour_name]
            existing = await session.scalar(
                select(Booking).where(Booking.client_id == client.id, Booking.tour_id == tour.id)
            )
            if existing is None:
                session.add(
                    Booking(
                        client_id=client.id,
                        tour_id=tour.id,
                        payment_status=payment,
                        amount_paid=amount,
                    )
                )
                session.add(
                    Interaction(
                        client_id=client.id,
                        type=InteractionType.booking,
                        content=f"Registered for #{tour.id} {tour.name} (seed)",
                    )
                )

        await session.commit()
        print(
            f"Seeded {len(MEETING_POINTS)} meeting points, {len(TOURS)} tours, "
            f"{len(CLIENTS)} clients, {len(bookings)} bookings."
        )


if __name__ == "__main__":
    asyncio.run(main())
