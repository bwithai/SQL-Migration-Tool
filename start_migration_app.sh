#!/bin/bash

echo "================================"
echo "Database Migration Tool"
echo "================================"
echo

echo "Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.8 or higher"
    exit 1
fi

python3 --version

echo
echo "Checking if required packages are installed..."
python3 -c "import streamlit" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "Installing required packages..."
    pip3 install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "ERROR: Failed to install packages"
        echo "Please run: pip3 install -r requirements.txt"
        exit 1
    fi
fi

echo
echo "Starting Database Migration Tool..."
echo "The application will open in your default web browser"
echo "Press Ctrl+C to stop the application"
echo

streamlit run app.py 