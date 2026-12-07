from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import QuestionForm, QuizForm, TakeQuizForm
from .models import AnswerOption, Attempt, Category, Question, Quiz


def get_author_quiz(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)
    if quiz.author != request.user and not request.user.is_staff:
        raise PermissionDenied
    return quiz


def catalog(request):
    quizzes = Quiz.objects.filter(is_published=True)
    search = request.GET.get("search", "").strip()[:100]
    category = request.GET.get("category", "")
    if search:
        quizzes = quizzes.filter(title__icontains=search)
    if category:
        try:
            quizzes = quizzes.filter(category_id=int(category))
        except ValueError:
            quizzes = quizzes.none()
    return render(request, "quizzes/catalog.html", {
        "quizzes": quizzes,
        "categories": Category.objects.all(),
        "search": search,
        "selected_category": category,
    })


def detail(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)
    can_edit = request.user.is_authenticated and (
        quiz.author == request.user or request.user.is_staff
    )
    if not quiz.is_published and not can_edit:
        raise Http404
    return render(request, "quizzes/detail.html", {"quiz": quiz, "can_edit": can_edit})


@login_required
def dashboard(request):
    return render(request, "quizzes/dashboard.html", {
        "my_quizzes": Quiz.objects.filter(author=request.user),
        "attempts": Attempt.objects.filter(user=request.user),
    })


@login_required
def create(request):
    form = QuizForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        quiz = form.save(commit=False)
        quiz.author = request.user
        quiz.save()
        return redirect("quizzes:edit", pk=quiz.pk)
    return render(request, "quizzes/quiz_form.html", {"form": form})


@login_required
def edit(request, pk):
    quiz = get_author_quiz(request, pk)
    form = QuizForm(request.POST if request.method == "POST" else None, instance=quiz)
    if request.method == "POST" and form.is_valid():
        quiz = form.save(commit=False)
        quiz.is_published = False
        quiz.save()
        messages.success(request, "Изменения сохранены. Викторину можно опубликовать.")
        return redirect("quizzes:edit", pk=quiz.pk)
    return render(request, "quizzes/quiz_form.html", {
        "form": form, "quiz": quiz, "questions": quiz.questions.all(),
    })


@login_required
@require_POST
def publish(request, pk):
    quiz = get_author_quiz(request, pk)
    errors = quiz.publication_errors()
    if errors:
        for error in errors:
            messages.error(request, error)
        return redirect("quizzes:edit", pk=pk)
    quiz.is_published = True
    quiz.save()
    return redirect("quizzes:detail", pk=pk)


@login_required
@require_POST
def unpublish(request, pk):
    quiz = get_author_quiz(request, pk)
    quiz.is_published = False
    quiz.save()
    return redirect("quizzes:edit", pk=pk)


@login_required
def delete(request, pk):
    quiz = get_author_quiz(request, pk)
    if request.method == "POST":
        quiz.delete()
        return redirect("quizzes:dashboard")
    return render(request, "quizzes/confirm_delete.html", {"object": quiz, "quiz": quiz})


@login_required
def question_edit(request, pk, question_pk=None):
    quiz = get_author_quiz(request, pk)
    if question_pk:
        question = get_object_or_404(Question, pk=question_pk, quiz=quiz)
    else:
        last_question = quiz.questions.order_by("-position").first()
        position = last_question.position + 1 if last_question else 1
        question = Question(quiz=quiz, position=position)

    form = QuestionForm(request.POST if request.method == "POST" else None, instance=question)
    if request.method == "POST" and form.is_valid():
        # Вопрос и его ответы сохраняются вместе.
        with transaction.atomic():
            question = form.save()
            question.options.all().delete()
            for number in range(1, 7):
                text = form.cleaned_data.get(f"answer_{number}")
                if text:
                    AnswerOption.objects.create(
                        question=question,
                        text=text,
                        position=number,
                        is_correct=str(number) == form.cleaned_data["correct_answer"],
                    )
            quiz.is_published = False
            quiz.save()
        return redirect("quizzes:edit", pk=pk)
    return render(request, "quizzes/question_form.html", {"form": form, "quiz": quiz})


@login_required
def question_delete(request, pk, question_pk):
    quiz = get_author_quiz(request, pk)
    question = get_object_or_404(Question, pk=question_pk, quiz=quiz)
    if request.method == "POST":
        question.delete()
        quiz.is_published = False
        quiz.save()
        return redirect("quizzes:edit", pk=pk)
    return render(request, "quizzes/confirm_delete.html", {
        "object": question, "quiz": quiz, "is_question": True,
    })


@login_required
def take(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk, is_published=True)
    if quiz.publication_errors():
        messages.error(request, "В этой викторине ещё не все вопросы заполнены.")
        return redirect("quizzes:detail", pk=pk)

    form = TakeQuizForm(quiz, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        score = 0
        for question in quiz.questions.all():
            answer_id = form.cleaned_data[f"question_{question.pk}"]
            answer = question.options.get(pk=answer_id)
            if answer.is_correct:
                score += 1

        attempt = Attempt.objects.create(
            user=request.user,
            quiz=quiz,
            quiz_title=quiz.title,
            score=score,
            total_questions=quiz.questions.count(),
        )
        return redirect("quizzes:result", pk=attempt.pk)
    return render(request, "quizzes/take.html", {"quiz": quiz, "form": form})


@login_required
def result(request, pk):
    attempt = get_object_or_404(Attempt, pk=pk)
    if attempt.user != request.user and not request.user.is_staff:
        raise PermissionDenied
    return render(request, "quizzes/result.html", {"attempt": attempt})
