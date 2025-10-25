from flask import Flask, render_template, send_from_directory, request, redirect, url_for, jsonify
import os
import pandas as pd
import json

app = Flask(__name__)

# Flask will automatically look for templates in 'templates/' and static files in 'static/'

def load_attendance_data():
    """Load and process attendance data from CSV"""
    try:
        df = pd.read_csv('data/processed_attendance.csv')
        
        # Clean and prepare the data
        employees = []
        for _, row in df.iterrows():
            # Convert efficiency to percentage if it's in decimal
            efficiency = float(row['efficiency'])
            if efficiency <= 1:
                efficiency = efficiency * 100
            
            # Convert punctuality to percentage if it's in decimal
            punctuality = float(row['punctuality'])
            if punctuality <= 1:
                punctuality = punctuality * 100
            
            # Calculate attendance rate (assuming 100% - absenteeism)
            attendance = 100 - (float(row['absenteeism_days']) * 2)  # Rough calculation
            attendance = max(0, min(100, attendance))  # Ensure it's between 0-100
            
            # Use the actual name from the CSV
            name = row['Name'] if 'Name' in row and pd.notna(row['Name']) else f"Employee {row['Fake_Id']}"
            
            # Create monthly performance data (simulated based on efficiency)
            base_score = efficiency
            monthly = []
            for i in range(12):
                # Add some variance around the base efficiency
                variance = (i % 3 - 1) * 5  # ±5 variance
                score = max(60, min(100, base_score + variance))
                monthly.append(int(score))
            
            # Map CSV clusters to website display clusters based on new order
            # CSV: 0=Consistent Performer, 1=Late Starter, 2=Erratic/At-Risk, 3=Silent Overworker
            # Website: 1=Silent Overworker(Green), 2=Consistent Performer(Blue), 3=Late Starter(Orange), 4=Erratic/At-Risk(Red)
            csv_cluster = int(row['Cluster'])
            cluster_mapping = {
                0: 2,  # Consistent Performer → Website Cluster 2 (Blue)
                1: 3,  # Late Starter → Website Cluster 3 (Orange)
                2: 4,  # Erratic / At-Risk → Website Cluster 4 (Red)
                3: 1   # Silent Overworker → Website Cluster 1 (Green)
            }
            
            # Extract work hours data
            cafeteria_hours = float(row.get('cafeteria_hours', 0)) if row.get('cafeteria_hours') else round(float(row.get('Avg_Cafeteria', 0)), 1)
            ooo_hours = float(row.get('avg_ooo_hours', 0)) if row.get('avg_ooo_hours') else round(float(row.get('Avg_OOO_hr', 0)), 1)
            office_hours = float(row.get('avg_office_hours', 0)) if row.get('avg_office_hours') else round(float(row.get('Avg_Office_hr', 0)), 1)
            break_hours = float(row.get('avg_break_hours', 0)) if row.get('avg_break_hours') else round(float(row.get('Avg_Break_hr', 0)), 1)
            
            employee = {
                'id': str(row['Fake_Id']),
                'name': name,
                'designation': row['Designation'],
                'efficiency': int(efficiency),
                'attendance': int(attendance),
                'bayHours': round(float(row['bay_hours']), 1),
                'cafeteriaHours': cafeteria_hours,
                'oooHours': ooo_hours,
                'officeHours': office_hours,
                'breakHours': break_hours,
                'score': int(efficiency),  # Performance score is based on efficiency
                'trend': 5 if efficiency > 75 else -2,  # Simple trend calculation
                'cluster': cluster_mapping[csv_cluster],  # Map CSV cluster to website cluster
                'clusterType': row['Behavior_Type'],  # Use the actual behavior type from CSV
                'punctuality': int(punctuality),
                'monthly': monthly,
                'account_code': row['Account_code'],
                'recruitment_type': row['Recruitment_Type']
            }
            employees.append(employee)
        
        return employees
    except Exception as e:
        print(f"Error loading CSV data: {e}")
        # Return mock data as fallback
        return [
            {
                'id': '789012', 'name': 'John Doe', 'designation': 'Senior Software Engineer',
                'efficiency': 92, 'attendance': 95, 'bayHours': 7.5, 'cafeteriaHours': 0.5, 'oooHours': 0.8,
                'officeHours': 8.0, 'breakHours': 1.0, 'score': 85, 'trend': 5, 
                'cluster': 2, 'clusterType': 'Consistent Performer', 'punctuality': 95,
                'monthly': [82, 88, 85, 90, 85, 88, 92, 85, 80, 88, 85, 90]
            }
        ]

@app.route('/')
def index():
    """Serve the main index page"""
    return render_template('index.html')

@app.route('/index.html')
def index_html():
    """Serve index.html directly"""
    return render_template('index.html')

@app.route('/login.html')
def login():
    """Serve the login page"""
    return render_template('login.html')

@app.route('/dashboard.html')
def dashboard():
    """Serve the dashboard page"""
    return render_template('dashboard.html')

@app.route('/employee-view.html')
def employee_view():
    """Serve the employee view page"""
    return render_template('employee-view.html')

@app.route('/api/employees')
def get_employees():
    """API endpoint to get all employee data"""
    employees = load_attendance_data()
    return jsonify(employees)

@app.route('/api/employee/<employee_id>')
def get_employee(employee_id):
    """API endpoint to get specific employee data"""
    employees = load_attendance_data()
    employee = next((emp for emp in employees if emp['id'] == employee_id), None)
    if employee:
        return jsonify(employee)
    return jsonify({'error': 'Employee not found'}), 404

@app.route('/api/search_employee')
def search_employee():
    """API endpoint to search employees by ID or name"""
    query = request.args.get('q', '').lower()
    employees = load_attendance_data()
    
    if not query:
        return jsonify({'error': 'Query parameter required'}), 400
    
    # Search by ID or name
    matching_employees = []
    for emp in employees:
        if (query in emp['id'].lower() or 
            query in emp['name'].lower() or 
            query in emp['designation'].lower() or
            query == emp['id'].lower()):  # Exact ID match
            matching_employees.append(emp)
    
    return jsonify(matching_employees)

@app.route('/api/organization_data')
def get_organization_data():
    """API endpoint to get organization-level aggregated data"""
    try:
        df = pd.read_csv('data/processed_attendance.csv')
        
        # Group by department (using a combination of designation and account code)
        department_data = []
        
        # Group by designation for department-level analysis
        grouped = df.groupby(['Designation', 'Account_code']).agg({
            'Fake_Id': 'count',  # Employee count
            'efficiency': 'mean',
            'punctuality': 'mean',
            'bay_hours': 'mean',
            'absenteeism_days': 'mean',
            'Cluster': 'mode'
        }).reset_index()
        
        for _, row in grouped.iterrows():
            # Calculate department name based on designation
            dept_name = {
                'AL': 'Management',
                'TDS': 'Technical Delivery',
                'SSE': 'Senior Engineering',
                'SE': 'Software Engineering'
            }.get(row['Designation'], 'Other')
            
            efficiency = float(row['efficiency'])
            if efficiency <= 1:
                efficiency = efficiency * 100
                
            punctuality = float(row['punctuality'])
            if punctuality <= 1:
                punctuality = punctuality * 100
            
            # Calculate attendance rate
            attendance = max(0, min(100, 100 - (float(row['absenteeism_days']) * 2)))
            
            # Determine burnout risk
            burnout_risk = 'Low'
            if efficiency < 60 or attendance < 85:
                burnout_risk = 'High'
            elif efficiency < 75 or attendance < 90:
                burnout_risk = 'Medium'
            
            dept_data = {
                'name': f"{dept_name} ({row['Account_code']})",
                'accountCode': row['Account_code'],
                'designation': row['Designation'],
                'employees': int(row['Fake_Id']),
                'efficiency': int(efficiency),
                'attendance': int(attendance),
                'burnoutRisk': burnout_risk
            }
            department_data.append(dept_data)
        
        return jsonify(department_data)
        
    except Exception as e:
        print(f"Error loading organization data: {e}")
        # Return mock data as fallback
        return jsonify([
            {'name': 'IT Development (TM)', 'accountCode': 'TM', 'designation': 'SSE', 'employees': 45, 'efficiency': 88, 'attendance': 96, 'burnoutRisk': 'Low'},
            {'name': 'HR (TM)', 'accountCode': 'TM', 'designation': 'AL', 'employees': 12, 'efficiency': 92, 'attendance': 98, 'burnoutRisk': 'Low'}
        ])

@app.route('/organisation-view.html')
def organisation_view():
    """Redirect to employee view since organization view is now integrated"""
    return redirect(url_for('employee_view'))

# Optional: Handle form submissions from login page
@app.route('/login', methods=['POST'])
def handle_login():
    """Handle login form submission"""
    # You can add authentication logic here later
    # For now, just redirect to dashboard
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    print("Starting Flask server...")
    print("Access your website at: http://localhost:5000")
    print("Available pages:")
    print("  - Home: http://localhost:5000/")
    print("  - Login: http://localhost:5000/login.html")
    print("  - Dashboard: http://localhost:5000/dashboard.html")
    print("  - Employee & Organization View: http://localhost:5000/employee-view.html")
    print("Available APIs:")
    print("  - All employees: http://localhost:5000/api/employees")
    print("  - Search employee: http://localhost:5000/api/search_employee?q=<query>")
    print("  - Organization data: http://localhost:5000/api/organization_data")
    
    app.run(debug=True, host='0.0.0.0', port=5000)