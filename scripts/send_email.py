import smtplib, sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# App password for SMTP email sending
APP_PASS = "auangrlmizdprnao"
SENDER = "aryadiwu@gmail.com"

def send_email(to, subject, body, is_html=False):
    msg = MIMEMultipart()
    msg['From'] = f"Arry / Arrau <{SENDER}>"
    msg['To'] = to
    msg['Subject'] = subject
    
    subtype = 'html' if is_html else 'plain'
    msg.attach(MIMEText(body, subtype))
    
    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()
    server.login(SENDER, APP_PASS)
    server.sendmail(SENDER, to, msg.as_string())
    server.quit()
    print("SUCCESS")

if __name__ == "__main__":
    if len(sys.argv) >= 4:
        to_addr = sys.argv[1]
        subj = sys.argv[2]
        body_text = sys.argv[3]
        send_email(to_addr, subj, body_text)
    else:
        print("Usage: python3 send_mail.py <to> <subject> <body>")
