from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from .ai_model.deforestation_ai import detect_deforestation
from django.core.files import File
from .models import DeforestationReport

# Create your views here. My Code 

from django.shortcuts import render, redirect
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth import authenticate, login,logout

    
def user_register(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        # Check if passwords match
        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect('user_register')

        # Check if username or email already exists
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return redirect('user_register')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists.")
            return redirect('user_register')

        # Create user
        user = User.objects.create_user(username=username, email=email, password=password)
        user.save()

        messages.success(request, "User registered successfully.")
        return redirect('user_login')

    return render(request, 'forest/register.html')

def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        # Authenticate user
        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            messages.success(request, "Logged in successfully.")
            # Redirect based on user role
            if user.is_staff:
                return redirect('admin_home')  # Redirect staff (admin) users
            else:
                return redirect('user_home')        # Redirect regular users
        else:
            messages.error(request, "Invalid credentials.")
            return redirect('user_home')

    return render(request, 'forest/login.html')


from django.db.models import Sum, Count, Avg, Max
from .models import DeforestationReport

def user_home(request):
    user = request.user
    
    # Get GLOBAL totals
    all_reports = DeforestationReport.objects.all()
    
    # Calculate totals from your actual model fields
    total_carbon_loss = all_reports.aggregate(Sum('carbon_loss'))['carbon_loss__sum'] or 0
    total_area_lost = all_reports.aggregate(Sum('area_lost'))['area_lost__sum'] or 0
    total_pixels_lost = all_reports.aggregate(Sum('lost_pixels'))['lost_pixels__sum'] or 0
    total_pixels = all_reports.aggregate(Sum('total_pixels'))['total_pixels__sum'] or 0
    total_reports = all_reports.count()
    avg_loss_percentage = all_reports.aggregate(Avg('loss_percentage'))['loss_percentage__avg'] or 0
    
    # Calculate meaningful percentages based on your actual data
    if total_pixels > 0:
        global_loss_percentage = (total_pixels_lost / total_pixels) * 100
    else:
        global_loss_percentage = 0
    
    # Get disaster statistics
    total_disasters = 0
    for report in all_reports:
        total_disasters += len(report.disasters)
    
    # Calculate forest health metrics (0-100 scale)
    # Higher = healthier, Lower = worse
    # Based on average loss percentage across all reports
    forest_health_score = max(0, 100 - avg_loss_percentage)
    
    # Carbon sequestration potential lost
    # Assuming 1 kg CO2 per square meter lost (adjust based on your research)
    carbon_impact_score = max(0, 100 - (total_carbon_loss / 10000))  # 10,000 kg as baseline
    
    context = {
        'user': user,
        # Actual totals
        'total_carbon_loss': round(total_carbon_loss, 2),
        'total_area_lost': round(total_area_lost, 2),
        'total_pixels_lost': total_pixels_lost,
        'total_pixels': total_pixels,
        'total_reports': total_reports,
        'avg_loss_percentage': round(avg_loss_percentage, 2),
        'global_loss_percentage': round(global_loss_percentage, 2),
        'total_disasters': total_disasters,
        
        # Health scores (0-100)
        'forest_health_score': round(forest_health_score, 2),
        'carbon_impact_score': round(carbon_impact_score, 2),
        
        # User-specific if logged in
        'user_reports_count': DeforestationReport.objects.filter(fk_user=user).count() if user.is_authenticated else 0,
    }
    
    return render(request, 'forest/user_home.html', context)

    
def logout_view(request):
    logout(request)
    return redirect('user_login')


from django.shortcuts import render
from .models import DeforestationReport

def deforestation_list(request):
    reports = DeforestationReport.objects.all().order_by("-created_at")
    return render(request, 'forest/deforestation_list.html', {"reports": reports})



############### Admin View Code #####################




from django.db.models import Sum, Count, Avg, Max
from django.db.models.functions import TruncMonth
from datetime import datetime, timedelta
from django.utils import timezone
import json
from django.contrib.auth.decorators import login_required, user_passes_test

# Check if user is admin
def is_admin(user):
    return user.is_staff or user.is_superuser

@login_required
@user_passes_test(is_admin)
def admin_home(request):
    user = request.user
    
    # Get all reports
    all_reports = DeforestationReport.objects.all()
    
    # Calculate totals
    total_carbon_loss = all_reports.aggregate(Sum('carbon_loss'))['carbon_loss__sum'] or 0
    total_area_lost = all_reports.aggregate(Sum('area_lost'))['area_lost__sum'] or 0
    total_reports = all_reports.count()
    total_users = User.objects.count()
    total_pixels_lost = all_reports.aggregate(Sum('lost_pixels'))['lost_pixels__sum'] or 0
    total_pixels = all_reports.aggregate(Sum('total_pixels'))['total_pixels__sum'] or 0
    
    # Average calculations
    avg_loss_percentage = all_reports.aggregate(Avg('loss_percentage'))['loss_percentage__avg'] or 0
    avg_carbon_per_report = total_carbon_loss / total_reports if total_reports > 0 else 0
    avg_area_per_report = total_area_lost / total_reports if total_reports > 0 else 0
    
    # Get disaster statistics
    total_disasters = 0
    high_risk_count = 0
    medium_risk_count = 0
    low_risk_count = 0
    
    for report in all_reports:
        total_disasters += len(report.disasters)
        for disaster in report.disasters:
            if isinstance(disaster, dict):
                risk = disaster.get('risk', '').lower()
                if risk == 'high':
                    high_risk_count += 1
                elif risk == 'medium':
                    medium_risk_count += 1
                elif risk == 'low':
                    low_risk_count += 1
    
    # Reports by month (for line chart) - Last 6 months
    last_6_months = timezone.now() - timedelta(days=180)
    reports_by_month = all_reports.filter(
        created_at__gte=last_6_months
    ).annotate(
        month=TruncMonth('created_at')
    ).values('month').annotate(
        count=Count('id'),
        avg_loss=Avg('loss_percentage'),
        total_carbon=Sum('carbon_loss')
    ).order_by('month')
    
    # Prepare monthly data for charts
    months = []
    report_counts = []
    avg_losses = []
    carbon_totals = []
    
    for data in reports_by_month:
        months.append(data['month'].strftime('%b %Y'))
        report_counts.append(data['count'])
        avg_losses.append(float(data['avg_loss'] or 0))
        carbon_totals.append(float(data['total_carbon'] or 0))
    
    # Recent reports (last 7 days)
    last_week = timezone.now() - timedelta(days=7)
    recent_reports = all_reports.filter(created_at__gte=last_week).order_by('-created_at')[:10]
    
    # Top users by report count
    top_users = User.objects.annotate(
        report_count=Count('deforestationreport')
    ).filter(report_count__gt=0).order_by('-report_count')[:5]
    
    context = {
        'user': user,
        # Summary stats
        'total_carbon_loss': round(total_carbon_loss, 2),
        'total_area_lost': round(total_area_lost, 2),
        'total_reports': total_reports,
        'total_users': total_users,
        'total_disasters': total_disasters,
        'avg_loss_percentage': round(avg_loss_percentage, 2),
        'avg_carbon_per_report': round(avg_carbon_per_report, 2),
        'avg_area_per_report': round(avg_area_per_report, 2),
        
        # Pixel data
        'total_pixels_lost': total_pixels_lost,
        'total_pixels': total_pixels,
        'global_loss_percentage': round((total_pixels_lost / total_pixels * 100), 2) if total_pixels > 0 else 0,
        
        # Risk data
        'high_risk_count': high_risk_count,
        'medium_risk_count': medium_risk_count,
        'low_risk_count': low_risk_count,
        
        # Chart data (convert to JSON strings)
        'months_json': json.dumps(months),
        'report_counts_json': json.dumps(report_counts),
        'avg_losses_json': json.dumps(avg_losses),
        'carbon_totals_json': json.dumps(carbon_totals),
        
        # Lists
        'recent_reports': recent_reports,
        'top_users': top_users,
    }
    
    return render(request, 'admin/admin_home.html', context)

from django.core.paginator import Paginator
from django.contrib.auth.models import User
from django.shortcuts import render 
from django.http import JsonResponse

def all_users(request):
    query = request.GET.get('q', '')
    users_list = User.objects.filter(username__icontains=query) | User.objects.filter(email__icontains=query)
    paginator = Paginator(users_list.order_by('-date_joined'), 5)  # 3 users per page
    page_number = request.GET.get('page')
    users = paginator.get_page(page_number)

    # AJAX request
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        html = ""
        for user in users:
            html += f"""
                <tr>
                    <td>{user.pk}</td>
                    <td>{user.id}</td>
                    <td>
                        <img src='/static/admin/images/faces/face1.jpg' alt='image' />
                        <span class='pl-2'>{user.username}</span>
                    </td>
                    <td>{user.email}</td>
                    <td>{user.date_joined.strftime('%d %b %Y')}</td>
                    <td>
                        <div class='badge badge-outline-{"primary" if user.is_staff else "success"}'>
                            {"Admin" if user.is_staff else "Normal User"}
                        </div>
                    </td>
                </tr>
            """
        if not users:
            html = "<tr><td colspan='6'>No users found.</td></tr>"

        # Pagination HTML
        pagination_html = ""
        if users.paginator.num_pages > 1:
            pagination_html += '<ul class="pagination justify-content-center mt-3">'
            if users.has_previous():
                pagination_html += f'<li class="page-item"><a class="page-link" href="?q={query}&page=1">&laquo;</a></li>'
                pagination_html += f'<li class="page-item"><a class="page-link" href="?q={query}&page={users.previous_page_number()}">&lsaquo;</a></li>'
            else:
                pagination_html += '<li class="page-item disabled"><span class="page-link">&laquo;</span></li>'
                pagination_html += '<li class="page-item disabled"><span class="page-link">&lsaquo;</span></li>'

            pagination_html += f'<li class="page-item active"><span class="page-link">{users.number}</span></li>'

            if users.has_next():
                pagination_html += f'<li class="page-item"><a class="page-link" href="?q={query}&page={users.next_page_number()}">&rsaquo;</a></li>'
                pagination_html += f'<li class="page-item"><a class="page-link" href="?q={query}&page={users.paginator.num_pages}">&raquo;</a></li>'
            else:
                pagination_html += '<li class="page-item disabled"><span class="page-link">&rsaquo;</span></li>'
                pagination_html += '<li class="page-item disabled"><span class="page-link">&raquo;</span></li>'
            pagination_html += '</ul>'

        return JsonResponse({'html': html, 'pagination': pagination_html})

    return render(request, 'admin/all_users.html', {
        'users': users,
        'query': query,
    })

from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

@csrf_exempt  # Or use CSRF token properly
@login_required
def delete_user(request, user_id):
    if request.method == 'POST':
        if not request.user.is_staff:
            return JsonResponse({'error': 'Permission denied'}, status=403)

        try:
            user = User.objects.get(pk=user_id)
            if user.is_staff:
                return JsonResponse({'error': 'Cannot delete admin users'}, status=403)
            user.delete()
            return JsonResponse({'success': True})
        except User.DoesNotExist:
            return JsonResponse({'error': 'User not found'}, status=404)

    return JsonResponse({'error': 'Invalid request method'}, status=400)



from django.db.models import Count
from django.shortcuts import render
from .models import DeforestationReport

def disaster_details(request):
    # Get all reports with disaster data
    reports = DeforestationReport.objects.all().order_by('-created_at')
    
    # Calculate statistics
    total_reports = reports.count()
    total_disasters = 0
    disaster_types = {}
    
    for report in reports:
        total_disasters += len(report.disasters)
        for disaster in report.disasters:
            if isinstance(disaster, dict):
                name = disaster.get('name', 'Unknown')
                if name in disaster_types:
                    disaster_types[name] += 1
                else:
                    disaster_types[name] = 1
    
    # Sort disaster types by frequency
    sorted_disaster_types = dict(sorted(disaster_types.items(), key=lambda x: x[1], reverse=True))
    
    context = {
        'reports': reports,
        'total_reports': total_reports,
        'total_disasters': total_disasters,
        'disaster_types': sorted_disaster_types,
        'disaster_types_json': json.dumps(list(sorted_disaster_types.keys())),
        'disaster_counts_json': json.dumps(list(sorted_disaster_types.values())),
    }
    
    return render(request, "admin/disaster_details.html", context)






## USERS VIEWS 

from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import send_mail

@csrf_exempt
def navbar(request):
    return render(request, "navbar/nav.html")

@csrf_exempt
def index(request):
    return render(request, "ai/index.html")

@csrf_exempt
def result(request):
    if request.method == "POST":

        before_image = request.FILES.get("before_image")
        after_image = request.FILES.get("after_image")

        # 🔹 NEW: get location
        location = request.POST.get("location")

        before_path = "media/before.png"
        after_path = "media/after.png"

        with open(before_path, "wb+") as f:
            for chunk in before_image.chunks():
                f.write(chunk)

        with open(after_path, "wb+") as f:
            for chunk in after_image.chunks():
                f.write(chunk)

        # 🔹 AI processing (UNCHANGED)
        result = detect_deforestation(before_path, after_path)

        # 🔹 SAVE TO DATABASE (NEW PART)
        report = DeforestationReport.objects.create(
            fk_user=request.user if request.user.is_authenticated else None,
            location=location,  # ✅ saved here
            lost_pixels=result.get("lost_pixels", 0),
            total_pixels=result.get("total_pixels", 0),
            loss_percentage=result.get("loss_percentage", 0),
            area_lost=result.get("area_lost", 0),
            carbon_loss=result.get("carbon_loss", 0),
            explanation=result.get("explanation", ""),
            disasters=result.get("disasters", [])
        )

        # 🔹 Attach images AFTER saving AI results
        with open(before_path, "rb") as bf:
            report.before_image.save("before.png", File(bf), save=False)

        with open(after_path, "rb") as af:
            report.after_image.save("after.png", File(af), save=False)

        report.save()

        # 🔥 SEND EMAIL NOTIFICATIONS TO ALL USERS
        send_notification_to_all_users(report)

        return render(request, "ai/result.html", {
            "location": report.location,
            "lost_pixels": report.lost_pixels,
            "total_pixels": report.total_pixels,
            "loss_percentage": report.loss_percentage,
            "area_lost": report.area_lost,
            "carbon_loss": report.carbon_loss,
            "explanation": report.explanation,
            "disasters": report.disasters
        })

    return render(request, "ai/result.html")

def send_notification_to_all_users(report):
    """
    Send HTML email notification about new deforestation report to all users
    """
    try:
        users = User.objects.filter(is_active=True)
        
        subject = f"🌳 Deforestation Alert: {report.loss_percentage:.1f}% Forest Loss"
        
        # Render HTML template
        html_message = render_to_string('emails/deforestation_alert.html', {'report': report})
        plain_message = strip_tags(html_message)
        
        for user in users:
            if user.email:
                send_mail(
                    subject=subject,
                    message=plain_message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    html_message=html_message,
                    fail_silently=True,
                )
        
        print(f"✅ HTML notifications sent to {users.count()} users")
        
    except Exception as e:
        print(f"❌ Error sending HTML notifications: {str(e)}")






from django.shortcuts import get_object_or_404  

def details(request, report_id):
    report = get_object_or_404(DeforestationReport, id=report_id)
    return render(request, "forest/details.html", {'report': report})