# PDF Question Answering (End-to-End NLP / GenAI Project)

An AI-powered document Question-Answering application built with **Google Gemini**, **LlamaIndex**, and **Streamlit**, featuring local vector embeddings via HuggingFace BGE and automated **CI/CD deployment to AWS (EC2 + ECR)** using Docker and GitHub Actions.

---

## 🏗️ End-to-End Deployment Architecture

```
[ Developer ]
      │
      ▼ (git push to main)
[ GitHub Repository ]
      │
      ▼ (triggers GitHub Actions Workflow)
┌──────────────────────────────────────────────┐
│ GitHub Actions CI/CD Pipeline                │
│                                              │
│ 1. Continuous Integration (Syntax/Lint Test) │
│ 2. Continuous Delivery    (Build & Push ECR) │
└──────────────────────┬───────────────────────┘
                       │
                       ▼ (Docker image pushed)
              [ AWS ECR Repository ]
                       │
                       ▼ (Triggered via Self-Hosted Runner)
┌──────────────────────────────────────────────┐
│ AWS EC2 Instance (Self-Hosted Runner)        │
│                                              │
│ 3. Continuous Deployment                     │
│    - Pull latest image from ECR              │
│    - Stop old container                      │
│    - Run container on port 8080              │
└──────────────────────┬───────────────────────┘
                       │
                       ▼
          [ Live Web App on Port 8080 ]
```

---

## 💻 Local Development

### 1. Configure API Key
Copy `.env.example` to `.env` and insert your Gemini API Key:
```bash
cp .env.example .env
```

### 2. Run Locally with Virtual Environment
```bash
# On Windows
.\venv\Scripts\streamlit.exe run app.py

# Or with activated venv:
streamlit run app.py
```
Open `http://localhost:8501`.

---

## 🚀 AWS & GitHub Actions CI/CD Setup

### Step 1: AWS IAM User Configuration
Create an IAM user (e.g. `github-actions-user`) with **Programmatic Access** and attach these policies:
1. `AmazonEC2ContainerRegistryFullAccess`
2. `AmazonEC2FullAccess`

Generate and save the **Access Key ID** and **Secret Access Key**.

---

### Step 2: Create AWS ECR Repository
1. Navigate to AWS Console -> **Amazon ECR** -> **Repositories**.
2. Click **Create repository**.
3. Name: `pdf-qa-app` (Visibility: Private).
4. Copy the repository URI (e.g. `123456789012.dkr.ecr.us-east-1.amazonaws.com/pdf-qa-app`).

---

### Step 3: Launch & Prepare AWS EC2 Instance
1. **AMI**: Ubuntu Server 22.04 or 24.04 LTS
2. **Instance Type**: `t2.micro` or `t3.micro` (Free-tier eligible)
3. **Security Group Inbound Rules**:
   - `Port 22` (SSH) — `My IP`
   - `Port 8080` (Custom TCP) — `0.0.0.0/0` (Anywhere)
4. Connect to your EC2 instance via SSH and configure Docker:
```bash
# Update and install Docker
sudo apt update -y
sudo apt upgrade -y
sudo apt install -y docker.io
sudo systemctl enable docker
sudo systemctl start docker

# Add ubuntu user to docker group (avoid sudo for docker commands)
sudo usermod -aG docker ubuntu
newgrp docker
```
5. Configure 4GB Swap Space (prevents memory bottlenecks on t2.micro):
```bash
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

---

### Step 4: Configure GitHub Self-Hosted Runner on EC2
1. In your GitHub repository, go to **Settings** -> **Actions** -> **Runners**.
2. Click **New self-hosted runner** -> Select **Linux** (x64).
3. Copy and run each command displayed on your EC2 terminal:
```bash
mkdir actions-runner && cd actions-runner
curl -o actions-runner-linux-x64.tar.gz -L <RUNNER_URL>
tar xzf ./actions-runner-linux-x64.tar.gz
./config.sh --url https://github.com/<USER>/<REPO> --token <TOKEN>
```
4. Install and start the runner as a background systemd service:
```bash
sudo ./svc.sh install
sudo ./svc.sh start
```

---

### Step 5: Configure GitHub Repository Secrets
In your GitHub repository, go to **Settings** -> **Secrets and variables** -> **Actions** -> **New repository secret**, and add:

| Secret Name | Value Example | Description |
| :--- | :--- | :--- |
| `AWS_ACCESS_KEY_ID` | `AKIAIOSFODNN7EXAMPLE` | IAM User Access Key |
| `AWS_SECRET_ACCESS_KEY` | `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY` | IAM User Secret Key |
| `AWS_REGION` | `us-east-1` | Your AWS region |
| `AWS_ECR_LOGIN_URI` | `123456789012.dkr.ecr.us-east-1.amazonaws.com` | ECR Registry root URI |
| `ECR_REPOSITORY_NAME` | `pdf-qa-app` | ECR Repository name |
| `GEMINI_API_KEY` | `AIzaSy...` | Your Google Gemini API Key |

---

### Step 6: Trigger the Deployment
Whenever you push to the `main` branch:
```bash
git add .
git commit -m "Deploy latest version via CI/CD"
git push origin main
```
GitHub Actions will automatically test, build, push to ECR, and deploy on your EC2 instance.

Access your live web app at:
```text
http://<YOUR-EC2-PUBLIC-IP>:8080
```
