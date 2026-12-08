from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

# Create your tests here.
class AuthenticationUrlTests(TestCase):
    def test_auth_templates_and_paths_are_available(self):
        self.assertContains(self.client.get(reverse('login')), 'Login')
        self.assertContains(self.client.get(reverse('register')), 'Register')
        self.assertRedirects(self.client.get(reverse('logout')), reverse('home'))

    def test_user_can_register_and_logout(self):
        response = self.client.post(reverse('register'), {
            'username': 'testuser',
            'email': 'test@example.com',
            'password1': 'StrongPass123!',
            'password2': 'StrongPass123!',
        })
        self.assertRedirects(response, reverse('home'))
        self.assertTrue(User.objects.filter(username='testuser').exists())

        self.client.get(reverse('logout'))
        self.assertFalse('_auth_user_id' in self.client.session)
