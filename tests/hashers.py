from django.contrib.auth.hashers import PBKDF2PasswordHasher


class FastHasher(PBKDF2PasswordHasher):
    """The production hash with fewer rounds. It only makes the tests faster."""

    iterations = 1000
