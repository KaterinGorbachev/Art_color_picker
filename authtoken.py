import os
import jwt
from flask import jsonify
from datetime import datetime, timezone, timedelta


def write_temporary_token(data:dict): 
    '''
    :param data: users_data from register/ login page
    :type data: dict
    '''

    payload = {
        **data, 
        'exp': datetime.now(tz=timezone.utc) + timedelta(days=30)
    }

    token = jwt.encode(payload, key=os.getenv('JWT_SECRET'), algorithm='HS256')

    return token


def validate_token(token, output=False): 
    '''
    :param token: JWT token 
    :param output: Boolean toggle controls function outputs token or not
    '''
    try: 
        decoded = jwt.decode(token, os.getenv('JWT_SECRET'), algorithms=['HS256'])

        if output: 
            return decoded
        
        return {"valid": True}
    
    except jwt.exceptions.DecodeError as e: 

        response = {"valid": False, "message": "Invalid Token"}
        return response
        
    except jwt.exceptions.ExpiredSignatureError as e: 

        response = {"valid": False, "message": "Token Expired"}
        return response
    

