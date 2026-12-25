from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Course(models.TextChoices):
    STARTER = "antipasti", "Antipasti"
    FIRST = "primi", "Primi"
    SECOND = "secondi", "Secondi"
    DESSERT = "dolci", "Dolci"


class Poll(models.Model):
    """Una votazione, con menu, nomi e voti suoi. Si apre con il suo PIN."""
    name = models.CharField(max_length=40)
    # Vuoto per la votazione principale, che usa il PIN scritto in .env.
    pin = models.CharField(max_length=30, unique=True, blank=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.name

    @property
    def is_main(self):
        return not self.pin


class Dish(models.Model):
    poll = models.ForeignKey(Poll, models.CASCADE, related_name="dishes")
    course = models.CharField(max_length=10, choices=Course.choices)
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.name


class Voter(models.Model):
    poll = models.ForeignKey(Poll, models.CASCADE, related_name="voters")
    name = models.CharField(max_length=30)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Vote(models.Model):
    dish = models.ForeignKey(Dish, models.CASCADE, related_name="votes")
    voter = models.ForeignKey(Voter, models.CASCADE, related_name="votes")
    score = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(10)])

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["dish", "voter"], name="one_vote_per_dish"),
            models.CheckConstraint(condition=models.Q(score__range=(1, 10)), name="score_1_to_10"),
        ]


def by_course(dishes):
    """[(portata, [piatti])] nell'ordine del menu."""
    dishes = list(dishes)
    return [(c, [d for d in dishes if d.course == c.value]) for c in Course]
