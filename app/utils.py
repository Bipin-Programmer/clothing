from django.contrib.auth.models import Group

POSITION_GROUPS = {
    'admin': 'admin',
    'staff': 'staff',
    'manager': 'manager',
    'super_admin': 'super_admin',
}

def assign_position_group(user, position):
    managed = Group.objects.filter(name__in=POSITION_GROUPS.values())
    user.groups.remove(*managed)
    group, _ = Group.objects.get_or_create(name=POSITION_GROUPS[position])
    user.groups.add(group)

def remove_position_groups(user):
    managed = Group.objects.filter(name__in=POSITION_GROUPS.values())
    user.groups.remove(*managed)