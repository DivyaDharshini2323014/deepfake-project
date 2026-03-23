# Deployment Guide

This guide covers deploying the Deepfake Detection app to production environments.

## Prerequisites

- Python 3.8+
- Git
- MongoDB instance (cloud or self-hosted)
- Domain name (for HTTPS)

## Local Deployment (Development)

```bash
# Clone repository
git clone <repo-url>
cd deepfake-detector

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Unix/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
pip install --index-url https://download.pytorch.org/whl/cu118 torch torchvision

# Configure environment
cp .env.example .env
# Edit .env with your settings

# Run development server
python app.py
```

## Production Deployment

### 1. Heroku Deployment

```bash
# Install Heroku CLI
# https://devcenter.heroku.com/articles/heroku-cli

# Login to Heroku
heroku login

# Create Heroku app
heroku create your-app-name

# Set environment variables
heroku config:set MONGO_URI=mongodb+srv://user:password@cluster.mongodb.net/
heroku config:set FLASK_SECRET=$(python -c 'import secrets; print(secrets.token_hex(32))')
heroku config:set DEBUG=False

# Deploy
git push heroku main

# View logs
heroku logs --tail
```

**Note**: Add `Procfile` to repository:
```
web: gunicorn app:app
```

**Note**: Create `runtime.txt`:
```
python-3.10.13
```

### 2. AWS EC2 Deployment

#### Setup EC2 Instance

```bash
# SSH into instance
ssh -i your-key.pem ec2-user@your-instance-ip

# Update system
sudo yum update -y

# Install Python and dependencies
sudo yum install -y python3 python3-pip git

# Install MongoDB client (optional)
python3 -m pip install pymongo
```

#### Deploy Application

```bash
# Clone repository
git clone <repo-url>
cd deepfake-detector

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
pip install -U gunicorn

# Configure environment
cp .env.example .env
# Edit .env with your MongoDB connection and settings

# Test locally
python app.py
```

#### Setup Systemd Service

Create `/etc/systemd/system/deepfake-detector.service`:

```ini
[Unit]
Description=Deepfake Detection Flask App
After=network.target

[Service]
User=ec2-user
WorkingDirectory=/home/ec2-user/deepfake-detector
ExecStart=/home/ec2-user/deepfake-detector/venv/bin/gunicorn -w 4 -b 0.0.0.0:5000 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start service:

```bash
sudo systemctl enable deepfake-detector
sudo systemctl start deepfake-detector
sudo systemctl status deepfake-detector
```

#### Setup Nginx Reverse Proxy

Install Nginx:

```bash
sudo yum install -y nginx
```

Configure `/etc/nginx/sites-available/deepfake-detector`:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    # Redirect HTTP to HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;

    # SSL certificates (use Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "DENY" always;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Increase timeout for video processing
        proxy_connect_timeout 600;
        proxy_send_timeout 600;
        proxy_read_timeout 600;
    }
}
```

Enable Nginx:

```bash
sudo systemctl enable nginx
sudo systemctl start nginx
```

#### Setup SSL with Let's Encrypt

```bash
sudo yum install certbot python3-certbot-nginx
sudo certbot certonly --standalone -d your-domain.com
```

### 3. Docker Deployment

Create `Dockerfile`:

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libsm6 libxext6 libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install PyTorch
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision

# Install Python dependencies
RUN pip install -r requirements.txt

# Copy application
COPY . .

# Expose port
EXPOSE 5000

# Set environment variables
ENV FLASK_APP=app.py
ENV PYTHONUNBUFFERED=1

# Run application
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:5000", "app:app"]
```

Create `docker-compose.yml`:

```yaml
version: '3.8'

services:
  mongo:
    image: mongo:latest
    ports:
      - "27017:27017"
    volumes:
      - mongo-data:/data/db
    environment:
      MONGO_INITDB_DATABASE: deepfake_detector

  web:
    build: .
    ports:
      - "5000:5000"
    environment:
      MONGO_URI: mongodb://mongo:27017/
      MONGO_DB_NAME: deepfake_detector
      FLASK_SECRET: ${FLASK_SECRET}
      DEBUG: "False"
    depends_on:
      - mongo
    volumes:
      - ./uploads:/app/uploads
      - ./static/results:/app/static/results

volumes:
  mongo-data:
```

Deploy:

```bash
docker-compose up -d
```

### 4. Azure App Service Deployment

```bash
# Install Azure CLI
# https://docs.microsoft.com/en-us/cli/azure/install-azure-cli

# Login to Azure
az login

# Create resource group
az group create --name deepfake-rg --location eastus

# Create App Service Plan
az appservice plan create --name deepfake-plan --resource-group deepfake-rg --sku FREE

# Create Web App
az webapp create --resource-group deepfake-rg --plan deepfake-plan --name deepfake-detector

# Configure deployment
az webapp deployment source config-zip --resource-group deepfake-rg --name deepfake-detector --src <path-to-zip>

# Set environment variables
az webapp config appsettings set --resource-group deepfake-rg --name deepfake-detector \
  --settings MONGO_URI="mongodb+srv://..." FLASK_SECRET="..." DEBUG="False"
```

## Database Backup & Recovery

### MongoDB Backup

```bash
# Local backup
mongodump --uri "mongodb://localhost:27017/" --out ./backup

# Backup to MongoDB Atlas
mongodump --uri "mongodb+srv://user:password@cluster.mongodb.net/" --out ./backup

# Restore
mongorestore ./backup
```

### Scheduled Backups (Linux/Mac)

Create `backup.sh`:

```bash
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_DIR="/backups/deepfake-detector"
mkdir -p $BACKUP_DIR

mongodump --uri "$MONGO_URI" --out $BACKUP_DIR/backup_$DATE

# Keep only last 7 backups
find $BACKUP_DIR -maxdepth 1 -type d -mtime +7 -exec rm -rf {} \;
```

Schedule with cron:

```bash
# Edit crontab
crontab -e

# Add line for daily backup at 2 AM
0 2 * * * /path/to/backup.sh
```

## Monitoring & Logging

### Application Logs

View logs with systemd:

```bash
sudo journalctl -u deepfake-detector -n 100 --follow
```

### Performance Monitoring

Install monitoring tools:

```bash
pip install prometheus-client flask-prometheus-metrics
```

### Alert Setup

Configure CloudWatch (AWS) or Azure Monitor:

```python
# Example: Alert if error rate > 5%
# Configured through AWS/Azure console
```

## Troubleshooting Production Issues

### App Won't Start

```bash
# Check logs
sudo journalctl -u deepfake-detector -n 50

# Test locally
source venv/bin/activate
python app.py

# Check imports
python -c "import app; print('OK')"
```

### MongoDB Connection Issues

```bash
# Test connection string
python -c "from pymongo import MongoClient; print(MongoClient('$MONGO_URI').admin.command('ping'))"

# Check network connectivity
ping your-mongodb-domain.com

# Verify credentials
mongosh "mongodb+srv://username:password@cluster.mongodb.net/"
```

### Out of Memory

```bash
# Check available memory
free -h

# Monitor process
top -p $(pgrep -f gunicorn)

# Reduce workers in production
gunicorn -w 2 app:app  # Instead of 4
```

### Slow Predictions

```bash
# Profile application
python -m cProfile -s cumulative app.py

# Check GPU availability
nvidia-smi

# Monitor system resources
htop
```

## Security Hardening

1. **Enable HTTPS**: Use Let's Encrypt (free SSL certificates)
2. **Set strong secrets**: `export FLASK_SECRET=$(python -c 'import secrets; print(secrets.token_hex(32))')`
3. **MongoDB authentication**: Use credentials in connection string
4. **Firewall rules**: Only allow necessary ports (80, 443)
5. **Regular updates**: `pip list --outdated` and update packages
6. **File permissions**: Secure upload directory permissions
7. **Rate limiting**: Add rate limiting for API endpoints

## Performance Tuning

1. **Enable GPU**: Install CUDA version of PyTorch
2. **Increase workers**: `gunicorn -w 8 app:app` (adjust based on CPU cores)
3. **Enable caching**: Cache model predictions for identical inputs
4. **Database indexes**: Already created automatically
5. **CDN**: Use CloudFront/Cloudflare for static assets

## Cost Optimization

- **Heroku**: Start with free tier, upgrade as needed
- **AWS**: Use spot instances, reserved instances for production
- **MongoDB**: Start with free tier MongoDB Atlas, upgrade based on usage
- **GPU**: Use only when needed, consider CPU-only for MVP

## Continued Maintenance

- Monitor application performance
- Review and update dependencies monthly
- Retrain model with new data periodically
- Backup database regularly
- Update OS security patches
- Monitor error rates and user feedback
