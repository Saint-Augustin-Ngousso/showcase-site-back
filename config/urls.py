from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from accounts import views as accounts
from content import seo
from content import views as content
from interactions import views as interactions

router = DefaultRouter()
router.register('users', accounts.UserViewSet, basename='user')

router.register('donation-accounts', content.DonationAccountViewSet, basename='donation-account')
router.register('projects', content.ProjectViewSet, basename='project')
router.register('munera', content.MunusViewSet, basename='munus')
router.register('priests', content.PriestViewSet, basename='priest')
router.register('mass-times', content.MassTimeViewSet, basename='mass-time')
router.register('appointments', content.AppointmentViewSet, basename='appointment')
router.register('sacraments', content.SacramentViewSet, basename='sacrament')
router.register('sectors', content.SectorViewSet, basename='sector')
router.register('cevs', content.CevViewSet, basename='cev')
router.register('descents', content.DescentViewSet, basename='descent')
router.register('platforms', content.PlatformViewSet, basename='platform')
router.register('associations', content.AssociationViewSet, basename='association')
router.register('choirs', content.ChoirViewSet, basename='choir')
router.register('councils', content.CouncilViewSet, basename='council')
router.register('commissions', content.CommissionViewSet, basename='commission')
router.register('prayers', content.PrayerViewSet, basename='prayer')
router.register('faith-questions', content.FaithQuestionViewSet, basename='faith-question')
router.register('news', content.NewsViewSet, basename='news')
router.register('events', content.EventViewSet, basename='event')
router.register('homilies', content.HomilyViewSet, basename='homily')
router.register('photos', content.PhotoViewSet, basename='photo')
router.register('downloads', content.DownloadViewSet, basename='download')
router.register('media-items', content.MediaItemViewSet, basename='media-item')
router.register('activites', content.ActivityViewSet, basename='activity')
router.register('history', content.HistoryChapterViewSet, basename='history')
router.register('agenda-imports', content.AgendaImportViewSet, basename='agenda-import')

router.register('intentions', interactions.PrayerIntentionViewSet, basename='intention')
router.register('testimonials', interactions.TestimonialViewSet, basename='testimonial')
router.register('requests', interactions.ContactRequestViewSet, basename='request')

api = [
    path('health/', lambda request: JsonResponse({'ok': True})),
    path('site/', content.site_payload),
    path('sitemap.xml', seo.sitemap),
    path('partage/enseignements/<int:pk>/', content.share_homily),
    path('settings/', content.ParishSettingsView.as_view()),
    path('dashboard/', interactions.dashboard),
    path('faith-questions/ask/', interactions.ask_faith_question),
    path('auth/config/', accounts.auth_config),
    path('auth/google/', accounts.google_login),
    path('auth/dev-login/', accounts.dev_login),
    path('auth/refresh/', TokenRefreshView.as_view()),
    path('auth/me/', accounts.me),
    path('', include(router.urls)),
]

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('api/', include(api)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = 'Paroisse Saint Augustin de Ngousso'
admin.site.site_title = 'Administration technique'
