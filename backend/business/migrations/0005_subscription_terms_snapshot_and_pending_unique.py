from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('business', '0004_notification_planfeature_subscriptionhistory_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='subscription',
            name='terms_snapshot',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AddConstraint(
            model_name='subscriptionrequest',
            constraint=models.UniqueConstraint(
                condition=models.Q(('status', 'PENDING')),
                fields=('cafe',),
                name='one_pending_subscription_request_per_cafe',
            ),
        ),
    ]
