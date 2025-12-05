#!/bin/bash

# Exit on error
set -e

echo "Starting deployment..."

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    if [ -f /etc/os-release ] && grep -q "Amazon Linux" /etc/os-release; then
        echo "Detected Amazon Linux. Installing Docker..."
        sudo dnf install -y docker
        sudo systemctl start docker
        sudo systemctl enable docker
        sudo usermod -aG docker $USER
        
        # Install Docker Compose Standalone (Global)
        echo "Installing Docker Compose..."
        sudo curl -SL https://github.com/docker/compose/releases/download/v2.27.0/docker-compose-linux-x86_64 -o /usr/local/bin/docker-compose
        sudo chmod +x /usr/local/bin/docker-compose
    else
        echo "Docker not found. Installing using official script..."
        curl -fsSL https://get.docker.com -o get-docker.sh
        sudo sh get-docker.sh
        sudo usermod -aG docker $USER
        rm get-docker.sh
    fi
    echo "Docker installed. You may need to log out and back in for group changes to take effect."
fi

# Check for .env file
if [ ! -f .env ]; then
    echo "WARNING: .env file not found! Please create one before running containers."
    exit 1
fi

# Pull and Build
echo "Building and starting containers..."
# Use sudo to avoid group membership issues in the current shell
if command -v docker-compose &> /dev/null; then
    sudo docker-compose -f ops/docker-compose.prod.yml up -d --build
else
    # Fallback to plugin
    docker compose -f ops/docker-compose.prod.yml up -d --build
fi

echo "Deployment complete! Check status with: docker compose -f ops/docker-compose.prod.yml ps"
