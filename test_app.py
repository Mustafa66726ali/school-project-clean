#!/usr/bin/env python3
# -*- coding: utf-8 -*-

try:
    from app import create_app
    print("Successfully imported create_app")
    
    app = create_app()
    print("Successfully created app")
    
    with app.app_context():
        print("App context created successfully")
        
        # Test accounting blueprint
        from app.controllers.accounting_controller import accounting_bp
        print("Successfully imported accounting_bp")
        
        # Test models
        from app.models.financial import FinancialSummary
        print("Successfully imported FinancialSummary")
        
        # Test template rendering
        from flask import render_template
        try:
            with app.test_client() as client:
                response = client.get('/accounting/')
                print(f"Accounting page response: {response.status_code}")
                if response.status_code != 200:
                    print(f"Response data: {response.data.decode('utf-8')[:500]}")
        except Exception as e:
            print(f"Error testing route: {e}")
            
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
