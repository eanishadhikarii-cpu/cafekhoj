from django.db import migrations


def backfill_cafe_codes(apps, schema_editor):
    Cafe = apps.get_model('cafes', 'Cafe')
    CafeIdSequence = apps.get_model('cafes', 'CafeIdSequence')

    seq, _ = CafeIdSequence.objects.get_or_create(
        name='cafe_code',
        defaults={'last_value': 0},
    )
    # Reserve every existing numeric code before assigning missing values. This
    # prevents a generated code for an early row from colliding with a legacy
    # code on a later row.
    counter = seq.last_value
    for code in Cafe.objects.exclude(cafe_code__isnull=True).exclude(cafe_code='').values_list('cafe_code', flat=True):
        if code.startswith('CK-') and code[3:].isdigit():
            counter = max(counter, int(code[3:]))

    for cafe in Cafe.objects.order_by('id'):
        if not cafe.cafe_code:
            counter += 1
            cafe.cafe_code = f"CK-{counter:06d}"
            cafe.save(update_fields=['cafe_code'])

    seq.last_value = counter
    seq.save(update_fields=['last_value'])


class Migration(migrations.Migration):
    dependencies = [
        ('cafes', '0005_cafeidsequence_cafe_cafe_code'),
    ]

    operations = [
        migrations.RunPython(backfill_cafe_codes, migrations.RunPython.noop),
    ]
