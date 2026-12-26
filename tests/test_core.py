import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.parser import ResumeParser
from src.matcher import JobMatcher
from src.qa_engine import QAEngine
from src.cover_letter import CoverLetterGenerator
from src.dispatcher import ATSDispatcher

sample_resume = """
Alex Morgan
alex.morgan@example.com | (555) 234-5678 | San Francisco, CA
https://linkedin.com/in/alexmorgan | https://github.com/alexmorgan

SUMMARY
Results-oriented Senior Software Engineer with 5+ years of experience specializing in Python, React, FastAPI, Docker, and SQL. Proven track record designing microservices and scaling cloud architectures.

SKILLS
Python, JavaScript, TypeScript, React, FastAPI, Docker, Kubernetes, AWS, SQL, PostgreSQL, Git, CI/CD, Rest API

EXPERIENCE
Senior Software Engineer - CloudScale Systems (2021 - Present)
- Architected RESTful microservices using Python FastAPI handling 15M daily requests.
- Deployed containerized applications with Docker and Kubernetes on AWS.

Software Engineer - DataTech Labs (2019 - 2021)
- Developed responsive web interfaces using React and TypeScript.
- Optimized PostgreSQL database queries reducing latency by 35%.

EDUCATION
Bachelor of Science in Computer Science - University of California, Berkeley (2019)
"""

sample_jd = """
We are hiring a Senior Backend Engineer at Stripe!
Requirements:
- 4+ years of professional backend development with Python, FastAPI, and SQL.
- Strong hands-on experience with Docker, AWS, and Microservices.
- Experience with Kubernetes and CI/CD pipelines.
- Bachelor's degree in Computer Science or related field.
"""

def test_pipeline():
    print("1. Testing Resume Parser...")
    parser = ResumeParser()
    profile = parser.parse(sample_resume, is_path=False)
    print(f"   Candidate: {profile['name']}, Email: {profile['email']}")
    print(f"   Skills ({len(profile['skills'])}): {', '.join(profile['skills'])}")
    assert profile["email"] == "alex.morgan@example.com"
    assert "Python" in profile["skills"]

    print("\n2. Testing Job Matcher...")
    matcher = JobMatcher()
    match = matcher.match(profile, sample_jd)
    print(f"   Match Score: {match['match_score']}%")
    print(f"   Matched Skills: {match['matched_skills']}")
    print(f"   Missing Skills: {match['missing_skills']}")
    assert match["match_score"] >= 80

    print("\n3. Testing QA Engine...")
    qa = QAEngine()
    questions = [
        "How many years of experience do you have with Python?",
        "Why do you want to work at our company?",
        "Are you authorized to work in this country?"
    ]
    answers = qa.answer_batch(questions, profile, sample_jd)
    for a in answers:
        print(f"   Q: {a['question']}")
        print(f"   A: {a['answer']}")

    print("\n4. Testing Cover Letter Generator...")
    cl_gen = CoverLetterGenerator()
    letter = cl_gen.generate(profile, "Senior Backend Engineer", "Stripe", sample_jd)
    print("   Letter generated successfully:")
    print("   " + letter.splitlines()[0])

    print("\n5. Testing ATS Dispatcher...")
    dispatcher = ATSDispatcher()
    payloads = dispatcher.export_all(profile, letter)
    print(f"   Greenhouse ATS formatted: {payloads['greenhouse']['ats_type']}")
    print(f"   Lever ATS formatted: {payloads['lever']['ats_type']}")
    print(f"   Workday ATS formatted: {payloads['workday']['ats_type']}")

    print("\n[SUCCESS] All core modules passed perfectly!")

if __name__ == "__main__":
    test_pipeline()
