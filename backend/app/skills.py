"""Skill dictionary with aliases, used for ATS keyword matching."""
import re

# canonical name -> aliases (lowercase). The canonical name is matched too.
SKILLS: dict[str, list[str]] = {
    # languages
    "Python": [], "Java": [], "JavaScript": ["js", "es6"], "TypeScript": [], "C++": ["cpp"], "C": [],
    "C#": ["csharp"], "Go": ["golang"], "Rust": [], "Kotlin": [], "Swift": [], "PHP": [], "Ruby": [], "R": [],
    "SQL": [], "Bash": ["shell scripting"], "HTML": ["html5"], "CSS": ["css3"], "Dart": [],
    # frontend
    "React": ["react.js", "reactjs"], "Next.js": ["nextjs"], "Angular": ["angularjs"], "Vue": ["vue.js", "vuejs"],
    "Redux": [], "Tailwind CSS": ["tailwind"], "Bootstrap": [], "Flutter": [], "React Native": [],
    # backend
    "Node.js": ["nodejs", "node"], "Express": ["express.js", "expressjs"], "Django": [], "Flask": [], "FastAPI": [],
    "Spring Boot": ["spring"], "REST API": ["restful", "rest apis", "restful apis"], "GraphQL": [],
    "Microservices": ["microservice"], "WebSockets": ["websocket", "socket.io"],
    # data
    "MySQL": [], "PostgreSQL": ["postgres"], "MongoDB": ["mongo"], "Redis": [], "SQLite": [], "Firebase": [],
    "Pandas": [], "NumPy": [], "Excel": ["ms excel"], "Power BI": ["powerbi"], "Tableau": [], "Spark": ["pyspark"],
    # AI / ML
    "Machine Learning": ["ml"], "Deep Learning": [], "TensorFlow": [], "PyTorch": [], "Keras": [],
    "Scikit-learn": ["sklearn", "scikit learn"], "OpenCV": [], "Computer Vision": [], "NLP": ["natural language processing"],
    "LLM": ["llms", "large language models", "large language model"], "Generative AI": ["genai", "gen ai"],
    "RAG": ["retrieval augmented generation", "retrieval-augmented generation"], "LangChain": [], "Hugging Face": ["huggingface", "transformers"],
    "Prompt Engineering": [], "Vector Database": ["vector db", "chromadb", "pinecone", "faiss", "vector store"],
    # cloud / devops
    "AWS": ["amazon web services", "ec2", "aws lambda"], "Azure": [], "GCP": ["google cloud"], "Docker": [],
    "Kubernetes": ["k8s"], "CI/CD": ["github actions", "jenkins", "continuous integration"], "Git": ["github", "gitlab"],
    "Linux": ["unix"], "Terraform": [],
    # IoT / embedded
    "IoT": ["internet of things"], "Arduino": [], "ESP32": ["esp32-cam", "esp8266"], "Raspberry Pi": [], "Embedded C": [],
    # CS fundamentals & practices
    "Data Structures": ["dsa", "data structures and algorithms"], "Algorithms": [], "OOP": ["object oriented", "object-oriented"],
    "DBMS": [], "Operating Systems": [], "Computer Networks": ["networking"], "System Design": [],
    "Agile": ["scrum"], "Unit Testing": ["pytest", "jest", "junit", "unit tests"], "JIRA": [],
    # soft skills
    "Communication": ["communication skills"], "Teamwork": ["team player", "collaboration"],
    "Problem Solving": ["problem-solving"], "Leadership": [],
}

_PATTERNS: dict[str, re.Pattern] = {}
for canon, aliases in SKILLS.items():
    terms = sorted({canon.lower(), *aliases}, key=len, reverse=True)
    # custom boundaries so "C++", "C#", ".js" and "CI/CD" work
    alt = "|".join(re.escape(t) for t in terms)
    _PATTERNS[canon] = re.compile(rf"(?<![a-z0-9+#]){'(?:' + alt + ')'}(?![a-z0-9+#])", re.I)

# Single letters / very ambiguous names need case-sensitive matching
_STRICT = {"C": re.compile(r"(?<![A-Za-z0-9+#])C(?![A-Za-z0-9+#/])"),
           "R": re.compile(r"(?<![A-Za-z0-9])R(?![A-Za-z0-9&])"),
           "Go": re.compile(r"(?<![A-Za-z0-9])(?:Go|Golang|golang)(?![A-Za-z0-9])")}


def find_skills(text: str) -> set[str]:
    found = set()
    for canon, pat in _PATTERNS.items():
        p = _STRICT.get(canon, pat)
        if p.search(text):
            found.add(canon)
    return found


def has_term(text: str, term: str) -> bool:
    """Does the text mention this keyword (or a known alias of it)?"""
    for canon, aliases in SKILLS.items():
        if term.lower() == canon.lower() or term.lower() in aliases:
            return bool(_STRICT.get(canon, _PATTERNS[canon]).search(text))
    return bool(re.search(rf"(?<![a-z0-9]){re.escape(term.lower())}(?![a-z0-9])", text.lower()))


def canonical(term: str) -> str:
    for canon, aliases in SKILLS.items():
        if term.lower() == canon.lower() or term.lower() in aliases:
            return canon
    return term.strip()
