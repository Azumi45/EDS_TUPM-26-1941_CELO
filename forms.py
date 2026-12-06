from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField
from wtforms.validators import InputRequired, Email, Length, EqualTo, ValidationError

def validate_tup_email(form, field):
    if not field.data or not field.data.strip().lower().endswith('@tup.edu.ph'):
        raise ValidationError('Only official @tup.edu.ph email addresses are permitted.')

class RegisterForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(), Email(), validate_tup_email])
    password = PasswordField('Password', validators=[InputRequired(), Length(min=6, message='Password must be at least 6 characters.')])
    confirm_password = PasswordField('Confirm Password', validators=[InputRequired(), EqualTo('password', message='Passwords must match.')])
    role = SelectField('Role', choices=[('researcher', 'Researcher'), ('admin', 'Admin'), ('viewer', 'Viewer')])
    submit = SubmitField('Create Account')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[InputRequired(), Email(), validate_tup_email])
    password = PasswordField('Password', validators=[InputRequired()])
    submit = SubmitField('Sign In')

class ActionForm(FlaskForm):
    submit = SubmitField('Submit')