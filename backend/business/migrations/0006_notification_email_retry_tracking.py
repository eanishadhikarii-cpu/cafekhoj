from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('business', '0005_subscription_terms_snapshot_and_pending_unique'),
    ]

    operations = [
        migrations.AddField(
            model_name='notification',
            name='email_attempts',
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='notification',
            name='email_last_attempt_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
