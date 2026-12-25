import django.db.models.deletion
from django.db import migrations, models


def keep_everything_in_the_first_poll(apps, schema_editor):
    poll = apps.get_model("voti", "Poll").objects.create(name="Natale 2026", pin="")
    for model in ("Dish", "Voter"):
        apps.get_model("voti", model).objects.update(poll=poll)


def link(related_name, **options):
    return models.ForeignKey(
        on_delete=django.db.models.deletion.CASCADE, related_name=related_name, to="voti.poll", **options
    )


class Migration(migrations.Migration):
    dependencies = [("voti", "0001_initial")]

    operations = [
        migrations.CreateModel(
            name="Poll",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=40)),
                ("pin", models.CharField(blank=True, max_length=30, unique=True)),
            ],
            options={"ordering": ["pk"]},
        ),
        migrations.AddField("dish", "poll", link("dishes", null=True)),
        migrations.AddField("voter", "poll", link("voters", null=True)),
        migrations.RunPython(keep_everything_in_the_first_poll, migrations.RunPython.noop),
        migrations.AlterField("dish", "poll", link("dishes")),
        migrations.AlterField("voter", "poll", link("voters")),
    ]
