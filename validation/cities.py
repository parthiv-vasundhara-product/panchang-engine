"""Reference cities (approximate city-centre coordinates; replace with the
reviewed location catalogue before treating results as final)."""
from app.domain.daily_panchang import Location

CITIES = [
    Location("ahmedabad", 23.0225, 72.5714, "Asia/Kolkata"),
    Location("dwarka", 22.2394, 68.9678, "Asia/Kolkata"),
    Location("somnath", 20.8880, 70.4013, "Asia/Kolkata"),
    Location("mumbai", 19.0760, 72.8777, "Asia/Kolkata"),
    Location("delhi", 28.6139, 77.2090, "Asia/Kolkata"),
    Location("varanasi", 25.3176, 82.9739, "Asia/Kolkata"),
    Location("kolkata", 22.5726, 88.3639, "Asia/Kolkata"),
    Location("chennai", 13.0827, 80.2707, "Asia/Kolkata"),
    Location("bengaluru", 12.9716, 77.5946, "Asia/Kolkata"),
    Location("guwahati", 26.1445, 91.7362, "Asia/Kolkata"),
]
