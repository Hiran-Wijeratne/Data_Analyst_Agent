#!/bin/bash

# Data Analyst Agent Setup Script

set -e

echo "🚀 Setting up Data Analyst Agent..."

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env file and add your OpenAI API key"
    echo "   OPENAI_API_KEY=your_actual_api_key_here"
    read -p "Press enter to continue after editing .env file..."
fi

# Create required directories
echo "📁 Creating required directories..."
mkdir -p /tmp/uploads
mkdir -p /tmp/sandbox
mkdir -p logs

# Build Docker images
echo "🔨 Building Docker images..."
docker-compose build

# Initialize database
echo "💾 Initializing database..."
docker-compose up -d postgres redis
sleep 10

# Run database migrations (if any)
echo "🗃️  Running database setup..."
docker-compose run --rm backend python -c "
from app.database import init_db
import asyncio
asyncio.run(init_db())
"

# Test the setup
echo "🧪 Testing the setup..."
docker-compose up -d
sleep 30

# Check if services are running
if curl -f http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ Backend is running!"
else
    echo "❌ Backend failed to start"
    docker-compose logs backend
    exit 1
fi

if curl -f http://localhost:8501 > /dev/null 2>&1; then
    echo "✅ Frontend is running!"
else
    echo "❌ Frontend failed to start"
    docker-compose logs frontend
    exit 1
fi

echo "🎉 Setup completed successfully!"
echo ""
echo "📊 Data Analyst Agent is now running:"
echo "   Frontend (Streamlit): http://localhost:8501"
echo "   Backend API: http://localhost:8000"
echo "   API Documentation: http://localhost:8000/docs"
echo ""
echo "💡 Next steps:"
echo "   1. Open http://localhost:8501 in your browser"
echo "   2. Upload a dataset using the sidebar"
echo "   3. Start chatting with your data!"
echo ""
echo "🛑 To stop the services: docker-compose down"
echo "📄 View logs: docker-compose logs -f [service_name]"