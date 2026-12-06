from flask import Flask, request, jsonify, render_template_string
import sqlite3
from pathlib import Path
from datetime import datetime


app = Flask(__name__)
DB_PATH = Path.cwd() / "caredesk.db"

# ---------------- DATABASE ----------------
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, age INTEGER, gender TEXT, phone TEXT, address TEXT,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, specialization TEXT, phone TEXT
    );
    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER, doctor_id INTEGER, appointment_date TEXT,
        reason TEXT, status TEXT DEFAULT 'Scheduled',
        FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE SET NULL,
        FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE SET NULL
    );
    CREATE TABLE IF NOT EXISTS visit_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER, doctor_id INTEGER, diagnosis TEXT,
        prescription TEXT, notes TEXT, created_at TEXT NOT NULL,
        FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE SET NULL,
        FOREIGN KEY(doctor_id) REFERENCES doctors(id) ON DELETE SET NULL
    );
    """)
    conn.commit()
    conn.close()



def payload():
    return request.get_json(silent=True) or {}



def clean(v):
    return "" if v is None else str(v).strip()



def rows(rows_obj):
    return [dict(r) for r in rows_obj]



def error(message, status=400):
    return jsonify({"error": message}), status



# ---------------- FRONTEND ----------------
PAGE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CareDesk - Hospital Management</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:Arial,Helvetica,sans-serif;background:#f4f7fb;color:#243247}
.layout{display:flex;min-height:100vh}.sidebar{width:245px;background:#123b46;color:#fff;padding:22px 14px;flex-shrink:0}
.brand{font-size:25px;font-weight:700;padding:10px;margin-bottom:24px}.brand span{color:#53d6bb}
.nav-btn{display:block;width:100%;border:0;background:transparent;color:#d5e5e8;text-align:left;padding:13px;margin:5px 0;border-radius:9px;font-size:15px;cursor:pointer}
.nav-btn:hover,.nav-btn.active{background:#20616b;color:white}.main{flex:1;padding:28px;min-width:0}.topbar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:22px}
.topbar h1{margin:0;font-size:27px}.sub{color:#7b899a;margin-top:7px;font-size:14px}.cards{display:grid;grid-template-columns:repeat(4,minmax(140px,1fr));gap:15px;margin-bottom:20px}
.card,.panel{background:white;border-radius:13px;padding:20px;box-shadow:0 3px 14px rgba(25,45,75,.05);margin-bottom:18px}.stat-title{color:#78869a;font-size:14px}.stat-number{font-size:29px;font-weight:bold;margin-top:12px;color:#173f49}
.panel h2{margin:0 0 15px;font-size:19px}.toolbar{display:flex;gap:9px;margin:12px 0;flex-wrap:wrap}.toolbar input{max-width:340px}
input,select,textarea{padding:11px;border:1px solid #dce3eb;border-radius:7px;font-size:14px;width:100%;background:white}input:focus,select:focus,textarea:focus{outline:2px solid #a9e4d9;border-color:#28a58c}
.form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px}.full{grid-column:1/-1}label{font-size:13px;color:#66758a;display:block;margin-bottom:6px}
button{border:0;border-radius:7px;padding:10px 14px;background:#138b78;color:white;cursor:pointer;font-size:14px}button:hover{background:#0c7565}.secondary{background:#e8f3f3;color:#21625d}.secondary:hover{background:#d8eaea}.danger{background:#fee9e9;color:#b43b3b}.danger:hover{background:#fbdada}
.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;margin-top:10px;min-width:650px}th,td{text-align:left;border-bottom:1px solid #edf0f4;padding:11px;font-size:13px;vertical-align:top}th{color:#78869a;background:#f8fafc;font-weight:600}td{color:#36465a}.badge{display:inline-block;background:#e3f5ee;color:#238568;padding:5px 9px;border-radius:20px;font-size:12px}.hidden{display:none!important}.message{margin:10px 0;color:#16836c;font-size:14px}.empty{text-align:center;color:#8a96a7;padding:22px}.actions{display:flex;gap:5px;flex-wrap:wrap}.small{padding:6px 9px;font-size:12px}.footer{margin-top:20px;color:#97a2b1;font-size:12px}
@media(max-width:900px){.cards{grid-template-columns:repeat(2,1fr)}}@media(max-width:650px){.layout{display:block}.sidebar{width:100%;padding:12px}.brand{margin-bottom:8px}.nav{display:flex;overflow-x:auto;gap:4px}.nav-btn{width:auto;white-space:nowrap}.main{padding:14px}.cards{gap:9px}.card{padding:14px}.stat-number{font-size:24px}.form-grid{grid-template-columns:1fr}.full{grid-column:auto}}
</style></head><body><div class="layout"><aside class="sidebar"><div class="brand">Care<span>Desk</span></div><div class="nav">
<button class="nav-btn active" data-page="dashboard">▦ Dashboard</button><button class="nav-btn" data-page="patients">♙ Patients</button><button class="nav-btn" data-page="doctors">⚕ Doctors</button><button class="nav-btn" data-page="appointments">▣ Appointments</button><button class="nav-btn" data-page="records">▤ Visit Records</button><button class="nav-btn" data-page="reports">▥ Reports</button>
</div></aside><main class="main"><div class="topbar"><div><h1 id="pageTitle">Dashboard</h1><div class="sub">Offline hospital management system</div></div><span class="badge">Local database</span></div><div id="content"></div><div class="footer">CareDesk prototype • Data saved on this computer in SQLite</div></main></div>
<script>
const content=document.getElementById('content');let page='dashboard';
function esc(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function api(url,options={}){const r=await fetch(url,{...options,headers:{'Content-Type':'application/json',...(options.headers||{})}});let d={};try{d=await r.json()}catch{}if(!r.ok)throw Error(d.error||'Request failed');return d;}
function showPage(p,btn){page=p;document.getElementById('pageTitle').textContent=({dashboard:'Dashboard',patients:'Patients',doctors:'Doctors',appointments:'Appointments',records:'Visit Records',reports:'Reports'})[p]||p;document.querySelectorAll('.nav-btn').forEach(b=>b.classList.toggle('active',b.dataset.page===p));render();}
document.querySelectorAll('.nav-btn').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.page,b)));
function table(headers,body){return `<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th>${h}</th>`).join('')}</tr></thead><tbody>${body||`<tr><td colspan="${headers.length}" class="empty">No records yet</td></tr>`}</tbody></table></div>`}
function panel(title,inner){return `<section class="panel"><h2>${title}</h2>${inner}</section>`}
function formField(label,id,placeholder='',type='text',full=false){return `<div class="${full?'full':''}"><label>${label}</label><input id="${id}" type="${type}" placeholder="${placeholder}"></div>`}
function selectField(label,id,options,full=false){return `<div class="${full?'full':''}"><label>${label}</label><select id="${id}">${options}</select></div>`}
async function render(){try{if(page==='dashboard')await dashboard();if(page==='patients')await patients();if(page==='doctors')await doctors();if(page==='appointments')await appointments();if(page==='records')await records();if(page==='reports')await reports();}catch(e){content.innerHTML=`<div class="panel message">${esc(e.message)}</div>`}}
async function dashboard(){const d=await api('/api/reports');const recent=await api('/api/appointments');content.innerHTML=`<div class="cards">${[['Patients',d.total_patients],['Doctors',d.total_doctors],['Appointments',d.total_appointments],['Visit records',d.total_visit_records]].map(x=>`<div class="card"><div class="stat-title">${x[0]}</div><div class="stat-number">${x[1]}</div></div>`).join('')}</div>${panel('Recent Appointments',table(['Patient','Doctor','Date','Status'],recent.slice(0,8).map(a=>`<tr><td>${esc(a.patient_name||'—')}</td><td>${esc(a.doctor_name||'—')}</td><td>${esc(a.appointment_date)}</td><td><span class="badge">${esc(a.status)}</span></td></tr>`).join('')))}<div class="panel"><h2>Welcome to CareDesk</h2><p>Use the sidebar to manage patients, doctors, appointments, visit records and reports.</p></div>`}
async function patients(){const data=await api('/api/patients');content.innerHTML=panel('Add Patient',`<form id="patientForm" class="form-grid">${formField('Patient name','pname','Full name')}${formField('Age','page','Age','number')}${selectField('Gender','pgender','<option value="">Select gender</option><option>Female</option><option>Male</option><option>Other</option>')}${formField('Phone','pphone','Phone number')}${formField('Address','paddress','Address', 'text',true)}<div class="full"><button>Add Patient</button></div></form><div id="msg" class="message"></div>`)+panel('Patient List',`<div class="toolbar"><input id="patientSearch" placeholder="Search patients by name or phone"></div><div id="patientTable"></div>`);document.getElementById('patientForm').onsubmit=async e=>{e.preventDefault();try{await api('/api/patients',{method:'POST',body:JSON.stringify({name:document.getElementById('pname').value,age:document.getElementById('page').value,gender:document.getElementById('pgender').value,phone:document.getElementById('pphone').value,address:document.getElementById('paddress').value})});document.getElementById('msg').textContent='Patient added';e.target.reset();await patients();}catch(err){document.getElementById('msg').textContent=err.message}};function draw(list){document.getElementById('patientTable').innerHTML=table(['ID','Name','Age','Gender','Phone','Address','Action'],list.map(p=>`<tr><td>${p.id}</td><td>${esc(p.name)}</td><td>${esc(p.age)}</td><td>${esc(p.gender)}</td><td>${esc(p.phone)}</td><td>${esc(p.address)}</td><td><button class="danger small" onclick="del('/api/patients/${p.id}')">Delete</button></td></tr>`).join(''));}draw(data);document.getElementById('patientSearch').oninput=e=>draw(data.filter(p=>(p.name+' '+p.phone).toLowerCase().includes(e.target.value.toLowerCase())));}
async function doctors(){const data=await api('/api/doctors');content.innerHTML=panel('Add Doctor',`<form id="doctorForm" class="form-grid">${formField('Doctor name','dname','Full name')}${formField('Specialization','dspec','Specialization')}${formField('Phone','dphone','Phone number')}<div class="full"><button>Add Doctor</button></div></form><div id="msg" class="message"></div>`)+panel('Doctors List',`<div id="doctorTable"></div>`);document.getElementById('doctorForm').onsubmit=async e=>{e.preventDefault();try{await api('/api/doctors',{method:'POST',body:JSON.stringify({name:document.getElementById('dname').value,specialization:document.getElementById('dspec').value,phone:document.getElementById('dphone').value})});e.target.reset();await doctors()}catch(err){document.getElementById('msg').textContent=err.message}};document.getElementById('doctorTable').innerHTML=table(['ID','Name','Specialization','Phone','Action'],data.map(d=>`<tr><td>${d.id}</td><td>${esc(d.name)}</td><td>${esc(d.specialization)}</td><td>${esc(d.phone)}</td><td><button class="danger small" onclick="del('/api/doctors/${d.id}')">Delete</button></td></tr>`).join(''));}
async function appointments(){const [patients,doctors,data]=await Promise.all([api('/api/patients'),api('/api/doctors'),api('/api/appointments')]);content.innerHTML=panel('Schedule Appointment',`<form id="appointmentForm" class="form-grid">${selectField('Patient','apatient','<option value="">Select patient</option>'+patients.map(p=>`<option value="${p.id}">${esc(p.name)}</option>`).join(''))}${selectField('Doctor','adoctor','<option value="">Select doctor</option>'+doctors.map(d=>`<option value="${d.id}">${esc(d.name)} — ${esc(d.specialization)}</option>`).join(''))}${formField('Date and time','adate','','datetime-local')}${formField('Reason','areason','Reason for appointment', 'text',true)}<div class="full"><button>Save Appointment</button></div></form>`)+panel('Appointments',`<div id="appointmentTable"></div>`);document.getElementById('appointmentForm').onsubmit=async e=>{e.preventDefault();try{await api('/api/appointments',{method:'POST',body:JSON.stringify({patient_id:document.getElementById('apatient').value,doctor_id:document.getElementById('adoctor').value,appointment_date:document.getElementById('adate').value,reason:document.getElementById('areason').value})});e.target.reset();await appointments()}catch(err){alert(err.message)}};document.getElementById('appointmentTable').innerHTML=table(['Patient','Doctor','Date','Reason','Status','Action'],data.map(a=>`<tr><td>${esc(a.patient_name||'—')}</td><td>${esc(a.doctor_name||'—')}</td><td>${esc(a.appointment_date)}</td><td>${esc(a.reason)}</td><td>${esc(a.status)}</td><td><button class="danger small" onclick="del('/api/appointments/${a.id}')">Delete</button></td></tr>`).join(''));}
async function records(){const [patients,doctors,data]=await Promise.all([api('/api/patients'),api('/api/doctors'),api('/api/records')]);content.innerHTML=panel('Add Visit Record',`<form id="recordForm" class="form-grid">${selectField('Patient','rpatient','<option value="">Select patient</option>'+patients.map(p=>`<option value="${p.id}">${esc(p.name)}</option>`).join(''))}${selectField('Doctor','rdoctor','<option value="">Select doctor</option>'+doctors.map(d=>`<option value="${d.id}">${esc(d.name)}</option>`).join(''))}${formField('Diagnosis','rdiagnosis','Diagnosis')}${formField('Prescription','rprescription','Prescription')}${formField('Notes','rnotes','Additional notes','text',true)}<div class="full"><button>Save Record</button></div></form>`)+panel('Visit Records',`<div id="recordTable"></div>`);document.getElementById('recordForm').onsubmit=async e=>{e.preventDefault();try{await api('/api/records',{method:'POST',body:JSON.stringify({patient_id:document.getElementById('rpatient').value,doctor_id:document.getElementById('rdoctor').value,diagnosis:document.getElementById('rdiagnosis').value,prescription:document.getElementById('rprescription').value,notes:document.getElementById('rnotes').value})});e.target.reset();await records()}catch(err){alert(err.message)}};document.getElementById('recordTable').innerHTML=table(['Patient','Doctor','Diagnosis','Prescription','Notes','Date','Action'],data.map(r=>`<tr><td>${esc(r.patient_name||'—')}</td><td>${esc(r.doctor_name||'—')}</td><td>${esc(r.diagnosis)}</td><td>${esc(r.prescription)}</td><td>${esc(r.notes)}</td><td>${esc(r.created_at)}</td><td><button class="danger small" onclick="del('/api/records/${r.id}')">Delete</button></td></tr>`).join(''));}
async function reports(){const d=await api('/api/reports');content.innerHTML=`<div class="cards">${[['Total Patients',d.total_patients],['Total Doctors',d.total_doctors],['Appointments',d.total_appointments],['Visit Records',d.total_visit_records]].map(x=>`<div class="card"><div class="stat-title">${x[0]}</div><div class="stat-number">${x[1]}</div></div>`).join('')}</div>${panel('System Summary',`<p>Patients registered: <b>${d.total_patients}</b></p><p>Doctors registered: <b>${d.total_doctors}</b></p><p>Appointments recorded: <b>${d.total_appointments}</b></p><p>Visit records saved: <b>${d.total_visit_records}</b></p><button onclick="window.print()" class="secondary">Print Report</button>`)}`;}
async function del(url){if(!confirm('Delete this item?'))return;try{await api(url,{method:'DELETE'});await render()}catch(e){alert(e.message)}}
showPage('dashboard');
</script></body></html>'''


@app.route("/")
def home():
    return render_template_string(PAGE)



# ---------------- PATIENT API ----------------
@app.route("/api/patients", methods=["GET"])
def get_patients():
    conn = get_db()
    result = conn.execute("SELECT * FROM patients ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify(rows(result))



@app.route("/api/patients", methods=["POST"])
def add_patient():
    d = payload()
    name = clean(d.get("name"))
    if not name:
        return error("Patient name is required")
    try:
        age = int(d["age"]) if clean(d.get("age")) else None
        if age is not None and not 0 <= age <= 150:
            return error("Enter a valid age")
    except ValueError:
        return error("Age must be a number")
    conn = get_db()
    cur = conn.execute("INSERT INTO patients(name,age,gender,phone,address,created_at) VALUES(?,?,?,?,?,?)",(name,age,clean(d.get("gender")),clean(d.get("phone")),clean(d.get("address")),datetime.now().isoformat(timespec="seconds")))
    conn.commit(); patient_id = cur.lastrowid; conn.close()
    return jsonify({"message":"Patient added","id":patient_id}),201


@app.route("/api/patients/<int:item_id>", methods=["PUT"])
def update_patient(item_id):
    d=payload(); name=clean(d.get("name"))
    if not name:return error("Patient name is required")
    try: age=int(d["age"]) if clean(d.get("age")) else None
    except ValueError:return error("Age must be a number")
    conn=get_db(); cur=conn.execute("UPDATE patients SET name=?,age=?,gender=?,phone=?,address=? WHERE id=?",(name,age,clean(d.get("gender")),clean(d.get("phone")),clean(d.get("address")),item_id));conn.commit();conn.close()
    if cur.rowcount==0:return error("Patient not found",404)
    return jsonify({"message":"Patient updated"})

@app.route("/api/patients/<int:item_id>", methods=["DELETE"])
def delete_patient(item_id):
    conn=get_db();cur=conn.execute("DELETE FROM patients WHERE id=?",(item_id,));conn.commit();conn.close()
    if cur.rowcount==0:return error("Patient not found",404)
    return jsonify({"message":"Patient deleted"})


# ---------------- DOCTOR API ----------------
@app.route("/api/doctors", methods=["GET"])
def get_doctors():
    conn=get_db();result=conn.execute("SELECT * FROM doctors ORDER BY id DESC").fetchall();conn.close();return jsonify(rows(result))
@app.route("/api/doctors", methods=["POST"])
def add_doctor():
    d=payload();name=clean(d.get("name"))
    if not name:return error("Doctor name is required")
    conn=get_db();cur=conn.execute("INSERT INTO doctors(name,specialization,phone) VALUES(?,?,?)",(name,clean(d.get("specialization")),clean(d.get("phone"))));conn.commit();doctor_id=cur.lastrowid;conn.close();return jsonify({"message":"Doctor added","id":doctor_id}),201
@app.route("/api/doctors/<int:item_id>",methods=["PUT"])
def update_doctor(item_id):
    d=payload();name=clean(d.get("name"))
    if not name:return error("Doctor name is required")
    conn=get_db();cur=conn.execute("UPDATE doctors SET name=?,specialization=?,phone=? WHERE id=?",(name,clean(d.get("specialization")),clean(d.get("phone")),item_id));conn.commit();conn.close()
    if cur.rowcount==0:return error("Doctor not found",404)
    return jsonify({"message":"Doctor updated"})
@app.route("/api/doctors/<int:item_id>",methods=["DELETE"])
def delete_doctor(item_id):
    conn=get_db();cur=conn.execute("DELETE FROM doctors WHERE id=?",(item_id,));conn.commit();conn.close()
    if cur.rowcount==0:return error("Doctor not found",404)
    return jsonify({"message":"Doctor deleted"})


# ---------------- APPOINTMENT API ----------------
@app.route("/api/appointments",methods=["GET"])
def get_appointments():
    conn=get_db();result=conn.execute("SELECT a.*,p.name patient_name,d.name doctor_name FROM appointments a LEFT JOIN patients p ON a.patient_id=p.id LEFT JOIN doctors d ON a.doctor_id=d.id ORDER BY a.appointment_date DESC").fetchall();conn.close();return jsonify(rows(result))
@app.route("/api/appointments",methods=["POST"])
def add_appointment():
    d=payload()
    if not clean(d.get("patient_id")) or not clean(d.get("doctor_id")):return error("Select a patient and doctor")
    conn=get_db()
    try:
        cur=conn.execute("INSERT INTO appointments(patient_id,doctor_id,appointment_date,reason,status) VALUES(?,?,?,?,?)",(int(d["patient_id"]),int(d["doctor_id"]),clean(d.get("appointment_date")),clean(d.get("reason")),clean(d.get("status")) or "Scheduled"));conn.commit();appointment_id=cur.lastrowid
    except (ValueError,sqlite3.IntegrityError):conn.close();return error("Invalid patient or doctor selection")
    conn.close();return jsonify({"message":"Appointment added","id":appointment_id}),201
@app.route("/api/appointments/<int:item_id>",methods=["PUT"])
def update_appointment(item_id):
    d=payload();status=clean(d.get("status"))
    if status not in ["Scheduled","Completed","Cancelled"]:return error("Status must be Scheduled, Completed or Cancelled")
    conn=get_db();cur=conn.execute("UPDATE appointments SET status=? WHERE id=?",(status,item_id));conn.commit();conn.close()
    if cur.rowcount==0:return error("Appointment not found",404)
    return jsonify({"message":"Appointment updated"})
@app.route("/api/appointments/<int:item_id>",methods=["DELETE"])
def delete_appointment(item_id):
    conn=get_db();cur=conn.execute("DELETE FROM appointments WHERE id=?",(item_id,));conn.commit();conn.close()
    if cur.rowcount==0:return error("Appointment not found",404)
    return jsonify({"message":"Appointment deleted"})


# ---------------- VISIT RECORD API ----------------
@app.route("/api/records",methods=["GET"])
def get_records():
    conn=get_db();result=conn.execute("SELECT r.*,p.name patient_name,d.name doctor_name FROM visit_records r LEFT JOIN patients p ON r.patient_id=p.id LEFT JOIN doctors d ON r.doctor_id=d.id ORDER BY r.created_at DESC").fetchall();conn.close();return jsonify(rows(result))
@app.route("/api/records",methods=["POST"])
def add_record():
    d=payload()
    try:patient_id=int(d.get("patient_id"))
    except (TypeError,ValueError):return error("Select a patient")
    doctor_id=None
    if clean(d.get("doctor_id")):
        try:doctor_id=int(d.get("doctor_id"))
        except ValueError:return error("Invalid doctor selection")
    conn=get_db()
    cur=conn.execute("INSERT INTO visit_records(patient_id,doctor_id,diagnosis,prescription,notes,created_at) VALUES(?,?,?,?,?,?)",(patient_id,doctor_id,clean(d.get("diagnosis")),clean(d.get("prescription")),clean(d.get("notes")),datetime.now().isoformat(timespec="seconds")));
    conn.commit();record_id=cur.lastrowid;conn.close();return jsonify({"message":"Record added","id":record_id}),201
@app.route("/api/records/<int:item_id>",methods=["DELETE"])
def delete_record(item_id):
    conn=get_db();cur=conn.execute("DELETE FROM visit_records WHERE id=?",(item_id,));conn.commit();conn.close()
    if cur.rowcount==0:return error("Record not found",404)
    return jsonify({"message":"Record deleted"})


# ---------------- REPORTS ----------------
@app.route("/api/reports",methods=["GET"])
def reports():
    conn=get_db()
    result={"total_patients":conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0],"total_doctors":conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0],"total_appointments":conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],"total_visit_records":conn.execute("SELECT COUNT(*) FROM visit_records").fetchone()[0],"scheduled_appointments":conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Scheduled'").fetchone()[0],"completed_appointments":conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Completed'").fetchone()[0],"cancelled_appointments":conn.execute("SELECT COUNT(*) FROM appointments WHERE status='Cancelled'").fetchone()[0]}
    conn.close();return jsonify(result)


if __name__ == "__main__":
    init_db()
    print("CareDesk database initialized.")
    print("Open http://127.0.0.1:5000 in your browser.")
    app.run(host="0.0.0.0",port=5000,debug=False)
