from flask import Flask
from services.screener_page import bp_screener
from services.portfolio_page import bp_portfolio

app = Flask(__name__)
#Connections blueprint pour faire plus propre
app.register_blueprint(bp_screener)
app.register_blueprint(bp_portfolio)

app.secret_key = "key_password_whatever" 

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)