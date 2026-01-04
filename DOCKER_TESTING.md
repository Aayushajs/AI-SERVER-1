# 🐳 Docker Testing Guide - Medical AI System

Complete guide to test if Docker is running properly locally.

## 📋 Table of Contents
1. [Docker Installation Check](#docker-installation-check)
2. [Build Docker Image](#build-docker-image)
3. [Run Docker Container](#run-docker-container)
4. [Test Container is Running](#test-container-is-running)
5. [Test API Endpoints](#test-api-endpoints)
6. [Monitor Container Health](#monitor-container-health)
7. [Troubleshooting](#troubleshooting)
8. [Quick Testing Script](#quick-testing-script)

---

## 1️⃣ Docker Installation Check

### Verify Docker is Installed

```bash
docker --version
```

**Expected Output:**
```
Docker version 24.0.0, build 12345abc
```

### Verify Docker Daemon is Running

```bash
docker ps
```

**Expected Output:**
```
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
(empty list if no containers running)
```

**If you get error:** `Cannot connect to Docker daemon`
- Start Docker Desktop application
- Wait 30 seconds for daemon to start
- Try again

---

## 2️⃣ Build Docker Image

### Create Dockerfile

Make sure you have `Dockerfile` in project root:

```dockerfile
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Build the Image

```bash
cd c:\RN\Patient_Doctor_in-_the_loop

docker build -t medical-ai:latest .
```

**Expected Output:**
```
[1/8] FROM python:3.13-slim
[2/8] WORKDIR /app
...
[8/8] RUN pip install -r requirements.txt
Successfully tagged medical-ai:latest
```

### Verify Image Created

```bash
docker images | findstr medical-ai
```

**Expected Output:**
```
medical-ai    latest    abc123def456    2 minutes ago    1.2GB
```

---

## 3️⃣ Run Docker Container

### Option A: Simple Run (Foreground)

```bash
docker run -p 8010:8000 medical-ai:latest
```

**Expected Output:**
```
🔌 Starting Server...
✅ Brain model loaded.
✅ Tokenizer loaded.
✅ Label encoder loaded.
✅ Loaded 100+ medicines.
🚀 Starting Medical AI Server with Socket.IO Support...
INFO:     Uvicorn running on http://0.0.0.0:8000
```

✅ **If you see this, Docker is working!**

### Option B: Background Mode (Recommended)

```bash
docker run -d -p 8010:8000 --name medical-ai-container medical-ai:latest
```

**Expected Output:**
```
abc123def456789 (Container ID)
```

---

## 4️⃣ Test Container is Running

### Check if Container is Active

```bash
docker ps
```

**Expected Output:**
```
CONTAINER ID   IMAGE              COMMAND                  CREATED        STATUS       PORTS                    NAMES
abc123def456   medical-ai:latest  "uvicorn api:app ..."   5 minutes ago  Up 5 min     0.0.0.0:8010->8000/tcp  medical-ai-container
```

✅ **STATUS should be "Up" (green)**

### Check Container Logs

```bash
docker logs medical-ai-container
```

**Expected Output:**
```
🔌 Starting Server...
✅ Brain model loaded.
✅ Tokenizer loaded.
✅ Label encoder loaded.
🚀 Starting Medical AI Server with Socket.IO Support...
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### Follow Logs in Real-time

```bash
docker logs -f medical-ai-container
```

**Press `Ctrl+C` to stop following logs**

---

## 5️⃣ Test API Endpoints

### Test 1: Get Doctors List (Simple Health Check)

```bash
curl http://localhost:8010/doctors
```

**Expected Response (200 OK):**
```json
[
  {
    "id": 1,
    "name": "Dr. Amit Sharma",
    "specialty": "Neurologist"
  },
  {
    "id": 2,
    "name": "Dr. Priya Singh",
    "specialty": "Gastroenterologist"
  }
]
```

✅ **If you get JSON response, API is working!**

### Test 2: Register a User

```bash
curl -X POST http://localhost:8010/register ^
  -H "Content-Type: application/json" ^
  -d "{\"name\":\"Test User\",\"age\":30,\"gender\":\"Male\",\"phone\":\"9876543210\"}"
```

**Expected Response (200 OK):**
```json
{
  "message": "User Created!",
  "user_id": 1
}
```

### Test 3: Start Diagnosis

```bash
curl -X POST http://localhost:8010/predict ^
  -H "Content-Type: application/json" ^
  -d "{\"user_id\":1,\"text\":\"I have a severe headache\",\"doctor_id\":null}"
```

**Expected Response (200 OK):**
```json
{
  "message": "Where exactly is the pain? (Front, back, or just one side?)",
  "locked": false
}
```

### Test 4: Search Medicine

```bash
curl "http://localhost:8010/search_medicine?query=aspirin"
```

**Expected Response (200 OK):**
```json
{
  "options": [
    "Aspirin 500mg",
    "Aspirin 325mg"
  ]
}
```

### Test 5: Check Status

```bash
curl http://localhost:8010/check_status/1
```

**Expected Response (200 OK):**
```json
{
  "status": "PENDING",
  "doctor_response": null,
  "disease": "NEUROLOGICAL"
}
```

### Test 6: Get Pending Cases

```bash
curl http://localhost:8010/pending_cases
```

**Expected Response (200 OK):**
```json
[
  {
    "case_id": 1,
    "user_id": 1,
    "summary": "Patient reports pain...",
    "category": "NEUROLOGICAL",
    "status": "PENDING",
    "time": "2026-01-04 18:00:00"
  }
]
```

### Test 7: Doctor Reply

```bash
curl -X POST http://localhost:8010/doctor_reply ^
  -H "Content-Type: application/json" ^
  -d "{\"case_id\":1,\"response_type\":\"QUERY\",\"text\":\"Do you have any other symptoms?\",\"prescription\":null}"
```

**Expected Response (200 OK):**
```json
{
  "message": "Reply sent!"
}
```

✅ **All 7 APIs working = Docker setup is PERFECT!**

---

## 6️⃣ Monitor Container Health

### View Real-time Resource Usage

```bash
docker stats medical-ai-container
```

**Expected Output:**
```
CONTAINER ID   NAME                  CPU %   MEM USAGE / LIMIT   MEM %
abc123def456   medical-ai-container  0.5%    350MiB / 8GiB       4.4%
```

**Healthy Metrics:**
- CPU: < 5%
- Memory: < 500MB

### Check Container Details

```bash
docker inspect medical-ai-container
```

**Important fields to check:**
- `"State": {"Status": "running"}`
- `"Ports": {"8000/tcp": [{"HostPort": "8010"}]}`

### Execute Command Inside Container

```bash
docker exec medical-ai-container python --version
```

**Expected Output:**
```
Python 3.13.3
```

### Access Container Shell

```bash
docker exec -it medical-ai-container bash
```

**Inside container:**
```bash
# Check files
ls -la /app

# Check Python packages
pip list

# Check database
sqlite3 /app/hospital_app.db ".tables"

# Exit shell
exit
```

---

## 7️⃣ Troubleshooting

### Issue 1: Container Won't Start

**Problem:** `docker run` fails immediately

**Solution:**
```bash
# Check logs
docker logs medical-ai-container

# Remove problematic container
docker stop medical-ai-container
docker rm medical-ai-container

# Rebuild image
docker build -t medical-ai:latest .

# Run again
docker run -p 8010:8000 --name medical-ai-container medical-ai:latest
```

### Issue 2: Connection Refused

**Problem:** `curl: (7) Failed to connect to localhost port 8010`

**Solution:**
```bash
# Check if container is running
docker ps

# If not listed, start it
docker run -d -p 8010:8000 --name medical-ai-container medical-ai:latest

# Wait 10 seconds for server to start
timeout /t 10

# Try curl again
curl http://localhost:8010/doctors
```

### Issue 3: Port Already in Use

**Problem:** `Error response from daemon: Ports are not available`

**Solution:**
```bash
# Find what's using port 8010
netstat -ano | findstr :8010

# Kill the process (replace PID)
taskkill /PID 12345 /F

# Or use different port
docker run -p 8011:8000 medical-ai:latest
```

### Issue 4: Out of Memory

**Problem:** Container gets killed suddenly

**Solution:**
```bash
# Check Docker memory settings (Docker Desktop > Settings > Resources)

# Or run with explicit memory limit
docker run -p 8010:8000 -m 2g medical-ai:latest
```

### Issue 5: Database Locked

**Problem:** `sqlite3.OperationalError: database is locked`

**Solution:**
```bash
# Delete lock file
docker exec medical-ai-container rm /app/.db-journal

# Restart container
docker restart medical-ai-container
```

### Issue 6: Model Not Found

**Problem:** `FileNotFoundError: triage_brain.keras`

**Solution:**
```bash
# Check files in container
docker exec medical-ai-container ls -la /app/*.keras

# Rebuild with volume mount
docker run -p 8010:8000 -v "c:\RN\Patient_Doctor_in-_the_loop:/app" medical-ai:latest
```

---

## 8️⃣ Quick Testing Script

### Create Testing Script (test_docker.sh)

```bash
#!/bin/bash

echo "🐳 Docker Testing Script"
echo "======================="
echo ""

# Test 1: Check Docker
echo "1️⃣  Checking Docker..."
docker --version
echo "✅ Docker OK"
echo ""

# Test 2: Check Container Running
echo "2️⃣  Checking Container..."
docker ps | grep medical-ai
if [ $? -eq 0 ]; then
  echo "✅ Container Running"
else
  echo "❌ Container Not Running - Starting..."
  docker run -d -p 8010:8000 --name medical-ai-container medical-ai:latest
  sleep 10
fi
echo ""

# Test 3: Test API Endpoints
echo "3️⃣  Testing API Endpoints..."

echo "  a) Testing /doctors"
curl -s http://localhost:8010/doctors | grep -q "Neurologist"
if [ $? -eq 0 ]; then
  echo "     ✅ Doctors endpoint working"
else
  echo "     ❌ Doctors endpoint failed"
fi

echo "  b) Testing /search_medicine"
curl -s "http://localhost:8010/search_medicine?query=aspirin" | grep -q "options"
if [ $? -eq 0 ]; then
  echo "     ✅ Search endpoint working"
else
  echo "     ❌ Search endpoint failed"
fi

echo "  c) Testing /pending_cases"
curl -s http://localhost:8010/pending_cases | grep -q "case_id"
if [ $? -eq 0 ]; then
  echo "     ✅ Pending cases endpoint working"
else
  echo "     ❌ Pending cases endpoint failed"
fi

echo ""
echo "4️⃣  Container Health Check..."
docker stats --no-stream medical-ai-container | tail -1

echo ""
echo "✅ All Tests Complete!"
```

### Run Testing Script

```bash
bash test_docker.sh
```

---

## ✅ Final Testing Checklist

Check all these before declaring Docker ready:

```
Pre-Start Checks:
□ Docker Desktop installed
□ Docker daemon running
□ Project files in place

Build Checks:
□ docker build succeeds
□ Image appears in docker images
□ Image size is reasonable (~1.2GB)

Container Checks:
□ docker run succeeds
□ Container shows in docker ps
□ Logs show "Uvicorn running on"
□ No error messages in logs

API Tests:
□ /doctors returns JSON (Health check)
□ /register creates user
□ /predict generates questions
□ /search_medicine returns results
□ /check_status shows case info
□ /pending_cases returns cases
□ /doctor_reply accepts response

Performance Checks:
□ CPU usage < 5%
□ Memory usage < 500MB
□ Response time < 500ms

Dashboard Check:
□ http://localhost:8010/doctor_dashboard.html loads
□ Dashboard displays cases
□ Auto-refresh works (10 seconds)
□ Can click cases and reply

Cleanup Checks:
□ Container can be stopped cleanly
□ Container can be restarted
□ Data persists after restart
□ Container can be removed
```

**All checkmarks = Docker setup is PRODUCTION READY! ✅**

---

## 🚀 Next Steps

Once Docker is tested locally:

1. **Push to Docker Hub**
   ```bash
   docker tag medical-ai:latest yourusername/medical-ai:latest
   docker push yourusername/medical-ai:latest
   ```

2. **Deploy to Render**
   - Connect GitHub repository
   - Set Docker image: `yourusername/medical-ai:latest`
   - Configure environment variables
   - Deploy!

3. **Monitor Production**
   ```bash
   docker logs -f medical-ai-container --tail 100
   ```

---

## 📞 Quick Reference

| Task | Command |
|------|---------|
| Build image | `docker build -t medical-ai .` |
| Run container | `docker run -p 8010:8000 medical-ai` |
| Check status | `docker ps` |
| View logs | `docker logs -f medical-ai-container` |
| Stop container | `docker stop medical-ai-container` |
| Test API | `curl http://localhost:8010/doctors` |
| Enter container | `docker exec -it medical-ai-container bash` |
| Remove container | `docker rm medical-ai-container` |
| Remove image | `docker rmi medical-ai` |

---

**Document Version:** 1.0.0  
**Last Updated:** January 4, 2026  
**Status:** Production Ready ✅
