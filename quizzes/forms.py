from django import forms

from .models import Question, Quiz


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ["title", "description", "category"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}


class QuestionForm(forms.ModelForm):
    answer_1 = forms.CharField(label="Вариант 1", max_length=500)
    answer_2 = forms.CharField(label="Вариант 2", max_length=500)
    answer_3 = forms.CharField(label="Вариант 3", max_length=500, required=False)
    answer_4 = forms.CharField(label="Вариант 4", max_length=500, required=False)
    answer_5 = forms.CharField(label="Вариант 5", max_length=500, required=False)
    answer_6 = forms.CharField(label="Вариант 6", max_length=500, required=False)
    correct_answer = forms.ChoiceField(
        label="Номер правильного варианта",
        choices=[("1", "1"), ("2", "2"), ("3", "3"), ("4", "4"), ("5", "5"), ("6", "6")],
    )

    class Meta:
        model = Question
        fields = ["text", "position"]
        widgets = {"text": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            for number, answer in enumerate(self.instance.options.all(), 1):
                self.initial[f"answer_{number}"] = answer.text
                if answer.is_correct:
                    self.initial["correct_answer"] = str(number)

    def clean_position(self):
        position = self.cleaned_data["position"]
        if position < 1:
            raise forms.ValidationError("Порядок должен быть не меньше 1.")
        return position

    def clean(self):
        data = super().clean()
        correct = data.get("correct_answer")
        if correct and not data.get(f"answer_{correct}"):
            self.add_error("correct_answer", "Правильный вариант должен быть заполнен.")

        answers = []
        for number in range(1, 7):
            text = data.get(f"answer_{number}")
            if text:
                if text.casefold() in answers:
                    self.add_error(f"answer_{number}", "Такой вариант уже есть.")
                answers.append(text.casefold())
        return data


class TakeQuizForm(forms.Form):
    def __init__(self, quiz, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Для каждого вопроса создаём поле с выбором одного ответа.
        for question in quiz.questions.all():
            self.fields[f"question_{question.pk}"] = forms.ChoiceField(
                label=question.text,
                choices=[(answer.pk, answer.text) for answer in question.options.all()],
                widget=forms.RadioSelect,
                error_messages={
                    "required": "Выберите ответ.",
                    "invalid_choice": "Такого варианта ответа нет в этом вопросе.",
                },
            )
