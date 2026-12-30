from django.db import migrations


def add_activity_chats(apps, schema_editor):
    db = schema_editor.connection.alias
    activities = apps.get_model('activities', 'Activity').objects.using(db)
    Chat = apps.get_model('chat', 'Chat')
    Chat.objects.using(db).bulk_create(
        Chat(activity_id=pk) for pk in activities.values_list('pk', flat=True).iterator()
    )


def remove_activity_chats(apps, schema_editor):
    apps.get_model('chat', 'Chat').objects.using(schema_editor.connection.alias).filter(activity__isnull=False).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('activities', '0001_initial'),
        ('chat', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(add_activity_chats, remove_activity_chats),
    ]
