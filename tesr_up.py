
from user_profile import (
    get_config,
    update_profile,
    update_keywords,
    get_identity_words,
    lock_config,
    unlock_config
)


print("1. Updating profile...")

update_profile(
    name="Guru",
    nicknames=["Gurum", "Vinoth"],
    positions=["Team Leader", "Developer"]
)

print("2. Adding custom alert keywords...")

update_keywords([
    "Assignment",
    "Deadline",
    "Presentation"
])

print("3. Reading identity words...")

print(get_identity_words())

print("4. Locking configuration...")

lock_config()

print("Locked:", get_config()["locked"])

print("5. Unlocking configuration...")

unlock_config()

print("Locked:", get_config()["locked"])

print("\nFINAL CONFIGURATION:")
print(get_config())
