"""
Models for the Student Attendance Management System.
Mirrors the data structures from the original Tkinter application.
"""
from django.db import models
from django.contrib.auth.models import User



DEPARTMENT_CHOICES = [
    ('BT', 'BT'),
    ('AET', 'AET'),
    ('IT', 'IT'),
    ('CSE', 'CSE'),
    ('ECE', 'ECE'),
]

SEMESTER_CHOICES = [(str(i), f'Semester {i}') for i in range(1, 9)]

STATUS_CHOICES = [
    ('Present', 'Present'),
    ('Absent', 'Absent'),
]


class Student(models.Model):
    """A student in a specific department and semester."""
    name = models.CharField(max_length=200)
    roll_number = models.CharField(max_length=50)
    semester = models.CharField(max_length=2, choices=SEMESTER_CHOICES)
    department = models.CharField(max_length=10, choices=DEPARTMENT_CHOICES)

    class Meta:
        unique_together = ('roll_number', 'semester', 'department')
        ordering = ['roll_number']

    def __str__(self):
        return f"{self.roll_number} — {self.name}"


class Subject(models.Model):
    """A subject offered by a department in a semester."""
    department = models.CharField(max_length=10, choices=DEPARTMENT_CHOICES)
    semester = models.CharField(max_length=2, choices=SEMESTER_CHOICES)
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50)

    class Meta:
        unique_together = ('code', 'department')
        ordering = ['code']

    def __str__(self):
        return f"{self.code} — {self.name}"


class Enrollment(models.Model):
    """Links a student to a subject they are enrolled in."""
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='enrollments')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='enrollments')

    class Meta:
        unique_together = ('student', 'subject')
        ordering = ['student__roll_number']

    def __str__(self):
        return f"{self.student.roll_number} → {self.subject.code}"


class AttendanceRecord(models.Model):
    """A single attendance entry for an enrolled student on a date."""
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='records')
    date = models.DateField()
    period = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='Present')

    class Meta:
        unique_together = ('enrollment', 'date', 'period')
        ordering = ['-date', 'period', 'enrollment__student__roll_number']

    def __str__(self):
        return f"{self.enrollment.student.roll_number} | {self.date} | P{self.period} | {self.status}"


class UserProfile(models.Model):
    ROLE_CHOICES = [
        ('admin', 'Admin'),
        ('teacher', 'Teacher'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='teacher')
    subjects = models.ManyToManyField(Subject, blank=True, related_name='teachers')

    def is_admin(self):
        return self.role == 'admin'

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

