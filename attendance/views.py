"""
Views for the Student Attendance Management System.
Handles all pages and AJAX API endpoints.
"""
import csv
import io
from datetime import date

from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse, HttpResponseForbidden
from django.contrib import messages
from django.db import IntegrityError
from django.db.models import Count, Q, F
from django.contrib.auth.decorators import login_required

from .models import (
    Student, Subject, Enrollment, AttendanceRecord,
    DEPARTMENT_CHOICES, SEMESTER_CHOICES,
)
from .forms import StudentForm, SubjectForm, CSVUploadForm, FilterForm


# ─────────────────────────────────────────────────────────────
#  DASHBOARD
# ─────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    """Home page with overview statistics."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    if is_admin:
        total_students = Student.objects.count()
        total_subjects = Subject.objects.count()
        total_enrollments = Enrollment.objects.count()
        total_attendance = AttendanceRecord.objects.count()

        # Per-department stats
        dept_stats = []
        for code, label in DEPARTMENT_CHOICES:
            dept_stats.append({
                'code': code,
                'students': Student.objects.filter(department=code).count(),
                'subjects': Subject.objects.filter(department=code).count(),
                'enrollments': Enrollment.objects.filter(
                    student__department=code
                ).count(),
            })
    else:
        teacher_subjects = request.user.profile.subjects.all()
        total_students = Student.objects.filter(enrollments__subject__in=teacher_subjects).distinct().count()
        total_subjects = teacher_subjects.count()
        total_enrollments = Enrollment.objects.filter(subject__in=teacher_subjects).count()
        total_attendance = AttendanceRecord.objects.filter(enrollment__subject__in=teacher_subjects).count()

        dept_stats = []
        for code, label in DEPARTMENT_CHOICES:
            dept_subjects = teacher_subjects.filter(department=code)
            if dept_subjects.exists():
                dept_stats.append({
                    'code': code,
                    'students': Student.objects.filter(
                        enrollments__subject__in=dept_subjects
                    ).distinct().count(),
                    'subjects': dept_subjects.count(),
                    'enrollments': Enrollment.objects.filter(
                        subject__in=dept_subjects
                    ).count(),
                })

    context = {
        'total_students': total_students,
        'total_subjects': total_subjects,
        'total_enrollments': total_enrollments,
        'total_attendance': total_attendance,
        'dept_stats': dept_stats,
        'today': date.today(),
    }
    return render(request, 'dashboard.html', context)



# ─────────────────────────────────────────────────────────────
#  STUDENTS
# ─────────────────────────────────────────────────────────────

@login_required
def students_view(request):
    """Student management: add, upload CSV, view."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    form = StudentForm()
    upload_form = CSVUploadForm()
    filter_form = FilterForm()
    student_list = []
    filter_dept = request.GET.get('department', '')
    filter_sem = request.GET.get('semester', '')

    # Customize filter choices for teachers
    if not is_admin:
        teacher_subjects = request.user.profile.subjects.all()
        allowed_depts = sorted(list(set(teacher_subjects.values_list('department', flat=True))))
        allowed_sems = sorted(list(set(teacher_subjects.values_list('semester', flat=True))))

        filter_form.fields['department'].choices = [(d, d) for d in allowed_depts]
        filter_form.fields['semester'].choices = [(s, f"Semester {s}") for s in allowed_sems]

    if request.method == 'POST':
        if not is_admin:
            return HttpResponseForbidden("Only administrators can add or upload students.")

        action = request.POST.get('action', '')

        if action == 'add_student':
            form = StudentForm(request.POST)
            if form.is_valid():
                try:
                    Student.objects.create(
                        name=form.cleaned_data['name'],
                        roll_number=form.cleaned_data['roll_number'],
                        semester=form.cleaned_data['semester'],
                        department=form.cleaned_data['department'],
                    )
                    messages.success(request, 'Student added successfully.')
                    form = StudentForm()
                except IntegrityError:
                    messages.error(
                        request,
                        f"Roll Number '{form.cleaned_data['roll_number']}' already exists "
                        f"in {form.cleaned_data['department']} Sem {form.cleaned_data['semester']}."
                    )

        elif action == 'upload_csv':
            upload_form = CSVUploadForm(request.POST, request.FILES)
            if upload_form.is_valid():
                result = _upload_students_csv(request.FILES['csv_file'])
                if result['error']:
                    messages.error(request, result['error'])
                else:
                    messages.success(
                        request,
                        f"Upload complete. Added: {result['added']}, Skipped: {result['skipped']}"
                    )

        return redirect(f"/students/?department={filter_dept}&semester={filter_sem}")

    # GET — filter and display
    if filter_dept and filter_sem:
        # Check permissions for teachers
        if not is_admin:
            has_subject = request.user.profile.subjects.filter(department=filter_dept, semester=filter_sem).exists()
            if not has_subject:
                messages.error(request, "You do not teach any subjects in this department and semester.")
                return redirect('/students/')

        student_list = Student.objects.filter(
            department=filter_dept, semester=filter_sem
        ).order_by('roll_number')
        filter_form = FilterForm(initial={
            'department': filter_dept,
            'semester': filter_sem,
        })
        # Re-bind choices if teacher
        if not is_admin:
            filter_form.fields['department'].choices = [(d, d) for d in allowed_depts]
            filter_form.fields['semester'].choices = [(s, f"Semester {s}") for s in allowed_sems]

    context = {
        'form': form,
        'upload_form': upload_form,
        'filter_form': filter_form,
        'students': student_list,
        'filter_dept': filter_dept,
        'filter_sem': filter_sem,
    }
    return render(request, 'students.html', context)


def _upload_students_csv(csv_file):
    """Parse and import students from an uploaded CSV file."""
    required = {'Name', 'Roll Number', 'Semester', 'Department'}
    try:
        decoded = csv_file.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(decoded))
        if not required.issubset(set(reader.fieldnames or [])):
            return {'error': f"CSV must have columns: {required}", 'added': 0, 'skipped': 0}
    except Exception as e:
        return {'error': f"Failed to read file: {e}", 'added': 0, 'skipped': 0}

    valid_depts = {c[0] for c in DEPARTMENT_CHOICES}
    valid_sems = {c[0] for c in SEMESTER_CHOICES}
    added, skipped = 0, 0

    for row in reader:
        name = row.get('Name', '').strip()
        roll = row.get('Roll Number', '').strip()
        sem = row.get('Semester', '').strip()
        dept = row.get('Department', '').strip().upper()

        if not (name and roll and sem in valid_sems and dept in valid_depts):
            skipped += 1
            continue
        try:
            Student.objects.create(name=name, roll_number=roll, semester=sem, department=dept)
            added += 1
        except IntegrityError:
            skipped += 1

    return {'error': None, 'added': added, 'skipped': skipped}


# ─────────────────────────────────────────────────────────────
#  SUBJECTS
# ─────────────────────────────────────────────────────────────

@login_required
def subjects_view(request):
    """Subject management: add, upload CSV, view."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    form = SubjectForm()
    upload_form = CSVUploadForm()
    filter_form = FilterForm()
    subject_list = []
    filter_dept = request.GET.get('department', '')
    filter_sem = request.GET.get('semester', '')

    # Customize filter choices for teachers
    if not is_admin:
        teacher_subjects = request.user.profile.subjects.all()
        allowed_depts = sorted(list(set(teacher_subjects.values_list('department', flat=True))))
        allowed_sems = sorted(list(set(teacher_subjects.values_list('semester', flat=True))))

        filter_form.fields['department'].choices = [(d, d) for d in allowed_depts]
        filter_form.fields['semester'].choices = [(s, f"Semester {s}") for s in allowed_sems]

    if request.method == 'POST':
        if not is_admin:
            return HttpResponseForbidden("Only administrators can add or upload subjects.")

        action = request.POST.get('action', '')

        if action == 'add_subject':
            form = SubjectForm(request.POST)
            if form.is_valid():
                try:
                    Subject.objects.create(
                        department=form.cleaned_data['department'],
                        semester=form.cleaned_data['semester'],
                        name=form.cleaned_data['name'],
                        code=form.cleaned_data['code'],
                    )
                    messages.success(request, 'Subject added successfully.')
                    form = SubjectForm()
                except IntegrityError:
                    messages.error(
                        request,
                        f"Subject Code '{form.cleaned_data['code']}' already exists "
                        f"for {form.cleaned_data['department']}."
                    )

        elif action == 'upload_csv':
            upload_form = CSVUploadForm(request.POST, request.FILES)
            if upload_form.is_valid():
                result = _upload_subjects_csv(request.FILES['csv_file'])
                if result['error']:
                    messages.error(request, result['error'])
                else:
                    messages.success(
                        request,
                        f"Upload complete. Added: {result['added']}, Skipped: {result['skipped']}"
                    )

        return redirect(f"/subjects/?department={filter_dept}&semester={filter_sem}")

    if filter_dept and filter_sem:
        # Check permissions for teachers
        if not is_admin:
            has_subject = request.user.profile.subjects.filter(department=filter_dept, semester=filter_sem).exists()
            if not has_subject:
                messages.error(request, "You do not teach any subjects in this department and semester.")
                return redirect('/subjects/')

        if is_admin:
            subject_list = Subject.objects.filter(
                department=filter_dept, semester=filter_sem
            ).order_by('code')
        else:
            subject_list = request.user.profile.subjects.filter(
                department=filter_dept, semester=filter_sem
            ).order_by('code')

        filter_form = FilterForm(initial={
            'department': filter_dept,
            'semester': filter_sem,
        })
        # Re-bind choices if teacher
        if not is_admin:
            filter_form.fields['department'].choices = [(d, d) for d in allowed_depts]
            filter_form.fields['semester'].choices = [(s, f"Semester {s}") for s in allowed_sems]

    context = {
        'form': form,
        'upload_form': upload_form,
        'filter_form': filter_form,
        'subjects': subject_list,
        'filter_dept': filter_dept,
        'filter_sem': filter_sem,
    }
    return render(request, 'subjects.html', context)


def _upload_subjects_csv(csv_file):
    """Parse and import subjects from an uploaded CSV file."""
    required = {'Department', 'Semester', 'Subject Name', 'Subject Code'}
    try:
        decoded = csv_file.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(decoded))
        if not required.issubset(set(reader.fieldnames or [])):
            return {'error': f"CSV must have columns: {required}", 'added': 0, 'skipped': 0}
    except Exception as e:
        return {'error': f"Failed to read file: {e}", 'added': 0, 'skipped': 0}

    valid_depts = {c[0] for c in DEPARTMENT_CHOICES}
    valid_sems = {c[0] for c in SEMESTER_CHOICES}
    added, skipped = 0, 0

    for row in reader:
        dept = row.get('Department', '').strip().upper()
        sem = row.get('Semester', '').strip()
        name = row.get('Subject Name', '').strip()
        code = row.get('Subject Code', '').strip()

        if not (name and code and sem in valid_sems and dept in valid_depts):
            skipped += 1
            continue
        try:
            Subject.objects.create(department=dept, semester=sem, name=name, code=code)
            added += 1
        except IntegrityError:
            skipped += 1

    return {'error': None, 'added': added, 'skipped': skipped}


# ─────────────────────────────────────────────────────────────
#  ENROLLMENT
# ─────────────────────────────────────────────────────────────

@login_required
def enrollment_view(request):
    """Enrollment management: enroll students into subjects."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    filter_form = FilterForm()
    upload_form = CSVUploadForm()

    if request.method == 'POST':
        action = request.POST.get('action', '')

        if action == 'enroll':
            subject_id = request.POST.get('subject_id')
            student_ids = request.POST.getlist('student_ids')

            if not subject_id:
                messages.warning(request, 'Please select a subject.')
            elif not student_ids:
                messages.warning(request, 'No students selected.')
            else:
                # Check permissions for teachers
                if not is_admin:
                    if not request.user.profile.subjects.filter(id=subject_id).exists():
                        return HttpResponseForbidden("You can only manage enrollments for subjects you teach.")

                added, skipped = 0, 0
                subject = Subject.objects.get(id=subject_id)
                for sid in student_ids:
                    try:
                        student = Student.objects.get(id=sid)
                        Enrollment.objects.create(student=student, subject=subject)
                        added += 1
                    except IntegrityError:
                        skipped += 1
                    except Student.DoesNotExist:
                        skipped += 1
                messages.success(
                    request,
                    f"Enrolled: {added}, Already enrolled / not found: {skipped}"
                )

        elif action == 'upload_csv':
            if not is_admin:
                return HttpResponseForbidden("Only administrators can upload enrollment CSVs.")
            upload_form = CSVUploadForm(request.POST, request.FILES)
            if upload_form.is_valid():
                result = _upload_enrollment_csv(request.FILES['csv_file'])
                if result['error']:
                    messages.error(request, result['error'])
                else:
                    messages.success(
                        request,
                        f"Upload complete. Added: {result['added']}, Skipped: {result['skipped']}"
                    )

        return redirect('/enrollment/')

    if is_admin:
        depts = DEPARTMENT_CHOICES
        sems = SEMESTER_CHOICES
    else:
        teacher_subjects = request.user.profile.subjects.all()
        allowed_depts_codes = teacher_subjects.values_list('department', flat=True).distinct()
        allowed_sems_codes = teacher_subjects.values_list('semester', flat=True).distinct()
        depts = [(code, label) for code, label in DEPARTMENT_CHOICES if code in allowed_depts_codes]
        sems = [(code, label) for code, label in SEMESTER_CHOICES if code in allowed_sems_codes]

    context = {
        'filter_form': filter_form,
        'upload_form': upload_form,
        'departments': depts,
        'semesters': sems,
    }
    return render(request, 'enrollment.html', context)


def _upload_enrollment_csv(csv_file):
    """Parse and import enrollments from an uploaded CSV file."""
    required = {'Department', 'Semester', 'Roll Number', 'Name', 'Subject Name', 'Subject Code'}
    try:
        decoded = csv_file.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(decoded))
        if not required.issubset(set(reader.fieldnames or [])):
            return {'error': f"CSV must have columns: {required}", 'added': 0, 'skipped': 0}
    except Exception as e:
        return {'error': f"Failed to read file: {e}", 'added': 0, 'skipped': 0}

    added, skipped = 0, 0
    for row in reader:
        dept = row.get('Department', '').strip().upper()
        sem = row.get('Semester', '').strip()
        roll = row.get('Roll Number', '').strip()
        subj_code = row.get('Subject Code', '').strip()

        if not (dept and sem and roll and subj_code):
            skipped += 1
            continue

        try:
            student = Student.objects.get(roll_number=roll, department=dept, semester=sem)
            subject = Subject.objects.get(code=subj_code, department=dept)
            Enrollment.objects.create(student=student, subject=subject)
            added += 1
        except (Student.DoesNotExist, Subject.DoesNotExist, IntegrityError):
            skipped += 1

    return {'error': None, 'added': added, 'skipped': skipped}


# ─────────────────────────────────────────────────────────────
#  ATTENDANCE
# ─────────────────────────────────────────────────────────────

@login_required
def attendance_view(request):
    """Attendance marking page."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    if request.method == 'POST':
        action = request.POST.get('action', '')

        if action == 'save_attendance':
            subject_id = request.POST.get('subject_id')
            if not subject_id:
                messages.warning(request, 'No subject selected.')
                return redirect('/attendance/')

            # Check permissions for teachers
            if not is_admin:
                if not request.user.profile.subjects.filter(id=subject_id).exists():
                    return HttpResponseForbidden("You can only mark attendance for subjects you teach.")

            subject = Subject.objects.get(id=subject_id)
            enrollments = Enrollment.objects.filter(subject=subject)
            today = date.today()
            period_raw = request.POST.get('period', '1')
            try:
                period = int(period_raw)
                if period < 1:
                    period = 1
            except ValueError:
                period = 1

            saved, already_marked = 0, 0
            for enrollment in enrollments:
                status_key = f"status_{enrollment.id}"
                status = request.POST.get(status_key, 'Absent')

                try:
                    AttendanceRecord.objects.create(
                        enrollment=enrollment,
                        date=today,
                        period=period,
                        status=status,
                    )
                    saved += 1
                except IntegrityError:
                    already_marked += 1

            if already_marked == enrollments.count() and enrollments.count() > 0:
                messages.warning(
                    request,
                    f"Attendance already marked for today (Period {period}) for all students."
                )
            elif saved > 0:
                messages.success(
                    request,
                    f"Attendance saved for {saved} student(s) on {today} (Period {period})."
                )
            else:
                messages.info(request, 'No students to mark attendance for.')

        return redirect('/attendance/')

    if is_admin:
        depts = DEPARTMENT_CHOICES
        sems = SEMESTER_CHOICES
    else:
        teacher_subjects = request.user.profile.subjects.all()
        allowed_depts_codes = teacher_subjects.values_list('department', flat=True).distinct()
        allowed_sems_codes = teacher_subjects.values_list('semester', flat=True).distinct()
        depts = [(code, label) for code, label in DEPARTMENT_CHOICES if code in allowed_depts_codes]
        sems = [(code, label) for code, label in SEMESTER_CHOICES if code in allowed_sems_codes]

    context = {
        'departments': depts,
        'semesters': sems,
        'periods': list(range(1, 9)),
        'today': date.today(),
    }
    return render(request, 'attendance.html', context)


# ─────────────────────────────────────────────────────────────
#  REPORTS
# ─────────────────────────────────────────────────────────────

@login_required
def reports_view(request):
    """Attendance report page."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    if is_admin:
        depts = DEPARTMENT_CHOICES
        sems = SEMESTER_CHOICES
    else:
        teacher_subjects = request.user.profile.subjects.all()
        allowed_depts_codes = teacher_subjects.values_list('department', flat=True).distinct()
        allowed_sems_codes = teacher_subjects.values_list('semester', flat=True).distinct()
        depts = [(code, label) for code, label in DEPARTMENT_CHOICES if code in allowed_depts_codes]
        sems = [(code, label) for code, label in SEMESTER_CHOICES if code in allowed_sems_codes]

    context = {
        'departments': depts,
        'semesters': sems,
    }
    return render(request, 'reports.html', context)


@login_required
def export_report(request):
    """Export attendance report as CSV (summary + date-wise columns)."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    subject_id = request.GET.get('subject_id')
    teacher_name = request.GET.get('teacher', '').strip()
    if not subject_id:
        messages.warning(request, 'No subject selected.')
        return redirect('/reports/')

    try:
        subject = Subject.objects.get(id=subject_id)
    except Subject.DoesNotExist:
        messages.error(request, 'Subject not found.')
        return redirect('/reports/')

    # Check permission
    if not is_admin:
        if not request.user.profile.subjects.filter(id=subject_id).exists():
            return HttpResponseForbidden("You can only export reports for subjects you teach.")

    enrollments = Enrollment.objects.filter(subject=subject).select_related('student')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{subject.code}_report.csv"'

    writer = csv.writer(response)
    writer.writerow(
        ['Name', 'Roll Number', 'Classes Held', 'Classes Attended', 'Attendance %', 'Teacher Name']
    )

    for enrollment in enrollments:
        records = AttendanceRecord.objects.filter(enrollment=enrollment)
        total = records.count()
        present = records.filter(status='Present').count()
        pct = f"{(present / total * 100):.1f}%" if total > 0 else "N/A"
        writer.writerow([
            enrollment.student.name,
            enrollment.student.roll_number,
            total,
            present,
            pct,
            teacher_name,
        ])

    return response


# ─────────────────────────────────────────────────────────────
#  AJAX API ENDPOINTS
# ─────────────────────────────────────────────────────────────

@login_required
def api_subjects(request):
    """Return subjects for a given department and semester as JSON."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    dept = request.GET.get('department', '')
    sem = request.GET.get('semester', '')

    if is_admin:
        subjects = Subject.objects.filter(department=dept, semester=sem).order_by('code')
    else:
        subjects = request.user.profile.subjects.filter(department=dept, semester=sem).order_by('code')

    data = [{'id': s.id, 'code': s.code, 'name': s.name} for s in subjects]
    return JsonResponse({'subjects': data})


@login_required
def api_students(request):
    """Return students for a given department and semester as JSON."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    dept = request.GET.get('department', '')
    sem = request.GET.get('semester', '')

    if not is_admin:
        # Teacher must teach at least one subject in this dept/sem
        has_subject = request.user.profile.subjects.filter(department=dept, semester=sem).exists()
        if not has_subject:
            return JsonResponse({'students': [], 'error': 'Permission denied'}, status=403)

    students = Student.objects.filter(department=dept, semester=sem).order_by('roll_number')
    data = [{'id': s.id, 'roll_number': s.roll_number, 'name': s.name} for s in students]
    return JsonResponse({'students': data})


@login_required
def api_enrolled(request):
    """Return enrolled students for a given subject as JSON."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    subject_id = request.GET.get('subject_id', '')
    if not subject_id:
        return JsonResponse({'enrolled': []})

    if not is_admin:
        if not request.user.profile.subjects.filter(id=subject_id).exists():
            return JsonResponse({'enrolled': [], 'error': 'Permission denied'}, status=403)

    enrollments = Enrollment.objects.filter(
        subject_id=subject_id
    ).select_related('student')

    data = [{
        'enrollment_id': e.id,
        'student_id': e.student.id,
        'roll_number': e.student.roll_number,
        'name': e.student.name,
    } for e in enrollments]

    return JsonResponse({'enrolled': data})


@login_required
def api_report(request):
    """Return attendance report data for a given subject as JSON."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    subject_id = request.GET.get('subject_id', '')
    if not subject_id:
        return JsonResponse({'report': []})

    if not is_admin:
        if not request.user.profile.subjects.filter(id=subject_id).exists():
            return JsonResponse({'report': [], 'error': 'Permission denied'}, status=403)

    try:
        subject = Subject.objects.get(id=subject_id)
    except Subject.DoesNotExist:
        return JsonResponse({'report': [], 'error': 'Subject not found'})

    enrollments = Enrollment.objects.filter(
        subject=subject
    ).select_related('student')

    report = []
    for enrollment in enrollments:
        total = AttendanceRecord.objects.filter(enrollment=enrollment).count()
        present = AttendanceRecord.objects.filter(
            enrollment=enrollment, status='Present'
        ).count()
        pct = round(present / total * 100, 1) if total > 0 else None
        report.append({
            'name': enrollment.student.name,
            'roll_number': enrollment.student.roll_number,
            'classes_held': total,
            'classes_attended': present,
            'percentage': pct,
        })

    return JsonResponse({
        'report': report,
        'subject_code': subject.code,
        'subject_name': subject.name,
    })


@login_required
def api_report_dates(request):
    """Return date-wise attendance matrix for a given subject as JSON."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    subject_id = request.GET.get('subject_id', '')
    if not subject_id:
        return JsonResponse({'students': [], 'dates': []})

    if not is_admin:
        if not request.user.profile.subjects.filter(id=subject_id).exists():
            return JsonResponse({'students': [], 'dates': [], 'error': 'Permission denied'}, status=403)

    try:
        subject = Subject.objects.get(id=subject_id)
    except Subject.DoesNotExist:
        return JsonResponse({'students': [], 'dates': [], 'error': 'Subject not found'})

    # All unique dates for this subject, ascending
    all_sessions = sorted(
        AttendanceRecord.objects.filter(
            enrollment__subject=subject
        ).order_by().values_list('date', 'period').distinct()
    )
    date_sessions = [
        {
            'date': d.strftime('%Y-%m-%d'),
            'period': p,
            'key': f"{d.strftime('%Y-%m-%d')}|{p}",
        }
        for d, p in all_sessions
    ]
    session_keys = [s['key'] for s in date_sessions]

    enrollments = Enrollment.objects.filter(
        subject=subject
    ).select_related('student').order_by('student__roll_number')

    students = []
    for enrollment in enrollments:
        records = AttendanceRecord.objects.filter(enrollment=enrollment)
        record_map = {
            f"{r.date.strftime('%Y-%m-%d')}|{r.period}": r.status
            for r in records
        }
        total = len(all_sessions)
        present = sum(1 for key in session_keys if record_map.get(key) == 'Present')
        pct = round(present / total * 100, 1) if total > 0 else None
        students.append({
            'name': enrollment.student.name,
            'roll_number': enrollment.student.roll_number,
            'statuses': record_map,
            'total': total,
            'present': present,
            'percentage': pct,
        })

    return JsonResponse({
        'subject_code': subject.code,
        'subject_name': subject.name,
        'dates': date_sessions,
        'students': students,
    })


# ─────────────────────────────────────────────────────────────
#  API DETAIL ENDPOINTS
# ─────────────────────────────────────────────────────────────

@login_required
def api_student_detail(request, pk):
    """Return a single student's data as JSON (for edit modal pre-fill)."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    try:
        s = Student.objects.get(pk=pk)
    except Student.DoesNotExist:
        return JsonResponse({'error': 'Student not found'}, status=404)

    if not is_admin:
        # Teacher can only view details if they teach in student's department & semester
        has_subject = request.user.profile.subjects.filter(department=s.department, semester=s.semester).exists()
        if not has_subject:
            return JsonResponse({'error': 'Permission denied'}, status=403)

    enrollment_count = Enrollment.objects.filter(student=s).count()
    attendance_count = AttendanceRecord.objects.filter(enrollment__student=s).count()

    return JsonResponse({
        'id': s.id,
        'name': s.name,
        'roll_number': s.roll_number,
        'semester': s.semester,
        'department': s.department,
        'enrollment_count': enrollment_count,
        'attendance_count': attendance_count,
    })


@login_required
def api_subject_detail(request, pk):
    """Return a single subject's data as JSON (for edit modal pre-fill)."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())

    try:
        s = Subject.objects.get(pk=pk)
    except Subject.DoesNotExist:
        return JsonResponse({'error': 'Subject not found'}, status=404)

    if not is_admin:
        if not request.user.profile.subjects.filter(id=s.id).exists():
            return JsonResponse({'error': 'Permission denied'}, status=403)

    enrollment_count = Enrollment.objects.filter(subject=s).count()
    attendance_count = AttendanceRecord.objects.filter(enrollment__subject=s).count()

    return JsonResponse({
        'id': s.id,
        'name': s.name,
        'code': s.code,
        'semester': s.semester,
        'department': s.department,
        'enrollment_count': enrollment_count,
        'attendance_count': attendance_count,
    })


@login_required
def api_attendance_records(request):
    """Return attendance records for a subject on a specific date+period as JSON."""
    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    subject_id = request.GET.get('subject_id', '')
    att_date = request.GET.get('date', '')
    period = request.GET.get('period', '')

    if not (subject_id and att_date):
        return JsonResponse({'records': []})

    if not is_admin:
        if not request.user.profile.subjects.filter(id=subject_id).exists():
            return JsonResponse({'records': [], 'error': 'Permission denied'}, status=403)

    filters = {
        'enrollment__subject_id': subject_id,
        'date': att_date,
    }
    if period:
        filters['period'] = period

    records = AttendanceRecord.objects.filter(
        **filters
    ).select_related('enrollment__student').order_by('enrollment__student__roll_number')

    data = [{
        'id': r.id,
        'enrollment_id': r.enrollment.id,
        'student_name': r.enrollment.student.name,
        'roll_number': r.enrollment.student.roll_number,
        'status': r.status,
        'period': r.period,
        'date': r.date.strftime('%Y-%m-%d'),
    } for r in records]

    return JsonResponse({'records': data})





# ─────────────────────────────────────────────────────────────
#  EDIT / DELETE VIEWS
# ─────────────────────────────────────────────────────────────

@login_required
def edit_student(request, pk):
    """Update a student's details."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        return HttpResponseForbidden("Only administrators can edit students.")

    try:
        student = Student.objects.get(pk=pk)
    except Student.DoesNotExist:
        messages.error(request, 'Student not found.')
        return redirect('/students/')

    name = request.POST.get('name', '').strip()
    roll_number = request.POST.get('roll_number', '').strip()
    semester = request.POST.get('semester', '').strip()
    department = request.POST.get('department', '').strip()

    if not (name and roll_number and semester and department):
        messages.error(request, 'All fields are required.')
        return redirect(f"/students/?department={department}&semester={semester}")

    try:
        student.name = name
        student.roll_number = roll_number
        student.semester = semester
        student.department = department
        student.save()
        messages.success(request, f"Student '{name}' updated successfully.")
    except IntegrityError:
        messages.error(
            request,
            f"Roll Number '{roll_number}' already exists in {department} Sem {semester}."
        )

    return redirect(f"/students/?department={department}&semester={semester}")


@login_required
def delete_student(request, pk):
    """Delete a student and all related enrollments/attendance."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        return HttpResponseForbidden("Only administrators can delete students.")

    try:
        student = Student.objects.get(pk=pk)
    except Student.DoesNotExist:
        messages.error(request, 'Student not found.')
        return redirect('/students/')

    dept = student.department
    sem = student.semester
    name = student.name
    student.delete()
    messages.success(request, f"Student '{name}' and all related records deleted.")
    return redirect(f"/students/?department={dept}&semester={sem}")


@login_required
def edit_subject(request, pk):
    """Update a subject's details."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        return HttpResponseForbidden("Only administrators can edit subjects.")

    try:
        subject = Subject.objects.get(pk=pk)
    except Subject.DoesNotExist:
        messages.error(request, 'Subject not found.')
        return redirect('/subjects/')

    name = request.POST.get('name', '').strip()
    code = request.POST.get('code', '').strip()
    semester = request.POST.get('semester', '').strip()
    department = request.POST.get('department', '').strip()

    if not (name and code and semester and department):
        messages.error(request, 'All fields are required.')
        return redirect(f"/subjects/?department={department}&semester={semester}")

    try:
        subject.name = name
        subject.code = code
        subject.semester = semester
        subject.department = department
        subject.save()
        messages.success(request, f"Subject '{code} — {name}' updated successfully.")
    except IntegrityError:
        messages.error(
            request,
            f"Subject Code '{code}' already exists for {department}."
        )

    return redirect(f"/subjects/?department={department}&semester={semester}")


@login_required
def delete_subject(request, pk):
    """Delete a subject and all related enrollments/attendance."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        return HttpResponseForbidden("Only administrators can delete subjects.")

    try:
        subject = Subject.objects.get(pk=pk)
    except Subject.DoesNotExist:
        messages.error(request, 'Subject not found.')
        return redirect('/subjects/')

    dept = subject.department
    sem = subject.semester
    code = subject.code
    subject.delete()
    messages.success(request, f"Subject '{code}' and all related records deleted.")
    return redirect(f"/subjects/?department={dept}&semester={sem}")


@login_required
def delete_enrollment(request, pk):
    """Remove a single enrollment (unenroll a student from a subject)."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        enrollment = Enrollment.objects.select_related('student', 'subject').get(pk=pk)
    except Enrollment.DoesNotExist:
        messages.error(request, 'Enrollment not found.')
        return redirect('/enrollment/')

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        if not request.user.profile.subjects.filter(id=enrollment.subject_id).exists():
            return HttpResponseForbidden("You can only manage enrollments for subjects you teach.")

    student_name = enrollment.student.name
    subject_code = enrollment.subject.code
    enrollment.delete()
    messages.success(
        request,
        f"Unenrolled '{student_name}' from '{subject_code}'."
    )
    return redirect('/enrollment/')


@login_required
def delete_attendance(request, pk):
    """Delete a single attendance record."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        record = AttendanceRecord.objects.select_related(
            'enrollment__student', 'enrollment__subject'
        ).get(pk=pk)
    except AttendanceRecord.DoesNotExist:
        messages.error(request, 'Attendance record not found.')
        return redirect('/attendance/')

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        if not request.user.profile.subjects.filter(id=record.enrollment.subject_id).exists():
            return HttpResponseForbidden("You can only modify attendance for subjects you teach.")

    student_name = record.enrollment.student.name
    record.delete()
    messages.success(request, f"Attendance record for '{student_name}' deleted.")
    return redirect('/attendance/')


@login_required
def edit_attendance(request, pk):
    """Update a single attendance record's status."""
    if request.method != 'POST':
        return JsonResponse({'error': 'POST required'}, status=405)

    try:
        record = AttendanceRecord.objects.select_related(
            'enrollment__student', 'enrollment__subject'
        ).get(pk=pk)
    except AttendanceRecord.DoesNotExist:
        messages.error(request, 'Attendance record not found.')
        return redirect('/attendance/')

    is_admin = request.user.is_superuser or (hasattr(request.user, 'profile') and request.user.profile.is_admin())
    if not is_admin:
        if not request.user.profile.subjects.filter(id=record.enrollment.subject_id).exists():
            return HttpResponseForbidden("You can only modify attendance for subjects you teach.")

    new_status = request.POST.get('status', '').strip()
    if new_status not in ('Present', 'Absent'):
        messages.error(request, 'Invalid status.')
        return redirect('/attendance/')

    old_status = record.status
    record.status = new_status
    record.save()
    messages.success(
        request,
        f"Updated '{record.enrollment.student.name}': {old_status} → {new_status}."
    )
    return redirect('/attendance/')

