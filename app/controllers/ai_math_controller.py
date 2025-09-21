from flask import Blueprint, request, jsonify
from flask_login import login_required
from typing import Any, Dict

# Local HF client service
from app.services.hf_client import HFMathClient, LocalMathClient

ai_math_bp = Blueprint('ai_math', __name__, url_prefix='/api/ai-math')


def _sympy_try_evaluate(expr: str) -> Dict[str, Any]:
    """Try to evaluate or solve expression using SymPy if available.
    - Returns {'ok': bool, 'value': str, 'kind': 'eval'|'solve'|None, 'error': str|None}
    """
    try:
        import sympy as sp
        from sympy.parsing.sympy_parser import parse_expr
    except Exception:
        return {'ok': False, 'value': None, 'kind': None, 'error': 'sympy_not_available'}

    try:
        text = (expr or '').strip()
        if not text:
            return {'ok': False, 'value': None, 'kind': None, 'error': 'empty_expr'}

        # If equation appears with ==, split and solve
        if '==' in text:
            lhs, rhs = text.split('==', 1)
            lhs = lhs.strip()
            rhs = rhs.strip()
            # Guess main symbol
            symbols = sorted({str(s) for s in sp.sympify(lhs).free_symbols | sp.sympify(rhs).free_symbols})
            var = sp.symbols(symbols[0]) if symbols else sp.symbols('x')
            sol = sp.solve(sp.Eq(sp.sympify(lhs), sp.sympify(rhs)), var)
            return {'ok': True, 'value': str(sol), 'kind': 'solve', 'error': None}
        else:
            # Attempt direct evaluation
            val = sp.N(sp.sympify(text))
            return {'ok': True, 'value': str(val), 'kind': 'eval', 'error': None}
    except Exception as e:
        return {'ok': False, 'value': None, 'kind': None, 'error': str(e)}


@ai_math_bp.route('/solve', methods=['POST'])
@login_required
def solve():
    try:
        data = request.get_json(silent=True) or {}
        query = (data.get('query') or '').strip()
        locale = (data.get('locale') or 'ar').strip() or 'ar'
        if not query:
            return jsonify({'success': False, 'message': 'query is required'}), 400

        # Prefer local model if configured
        result = None
        if LocalMathClient.available():
            result = LocalMathClient.solve(query, locale=locale)
            if not result.get('success'):
                # soft fallback to HF
                if HFMathClient.available():
                    result = HFMathClient.solve(query, locale=locale)
        elif HFMathClient.available():
            result = HFMathClient.solve(query, locale=locale)
        else:
            result = {'success': False, 'error': 'No AI model configured (set LOCAL_LLM_MODEL or HUGGINGFACE_API_URL/HUGGINGFACE_API_KEY)'}

        if not result.get('success'):
            sp_try = _sympy_try_evaluate(query)
            return jsonify({
                'success': False,
                'message': result.get('error', 'AI request failed'),
                'fallback_sympy': sp_try,
            }), 502

        mathjs_expr = result.get('mathjs') or ''
        steps = result.get('steps') or ''
        sympy_expr = result.get('sympy') or ''
        result_value = result.get('result') or ''

        # Validate/compute using SymPy where possible
        sympy_check = None
        if sympy_expr:
            sympy_check = _sympy_try_evaluate(sympy_expr)
        elif mathjs_expr:
            # Attempt to interpret mathjs_expr with SymPy heuristically
            # Replace caret with ** for SymPy
            candidate = (mathjs_expr or '').replace('^', '**')
            sympy_check = _sympy_try_evaluate(candidate)

        # If AI didn't provide useful steps, enhance with SymPy solution
        if not steps or steps in ['لم يتمكن النموذج من تقديم حل واضح', 'غير محدد']:
            sympy_direct = _sympy_try_evaluate(query)
            if sympy_direct.get('ok'):
                if sympy_direct.get('kind') == 'solve':
                    steps = f"حل المعادلة باستخدام SymPy:\n{query}\nالحل: {sympy_direct.get('value')}"
                    result_value = sympy_direct.get('value', result_value)
                elif sympy_direct.get('kind') == 'eval':
                    steps = f"تقييم التعبير باستخدام SymPy:\n{query} = {sympy_direct.get('value')}"
                    result_value = sympy_direct.get('value', result_value)
                mathjs_expr = mathjs_expr or query.replace('^', '**').replace('==', '=')
            elif not steps:
                steps = f"المعادلة المدخلة: {query}\nيرجى التحقق من صحة الصيغة الرياضية"

        resp: Dict[str, Any] = {
            'success': True,
            'mathjs': mathjs_expr,
            'steps': steps,
            'result': result_value,
            'sympy_expr': sympy_expr,
            'sympy_check': sympy_check,
        }

        return jsonify(resp)
    except Exception as e:
        return jsonify({'success': False, 'message': f'AI endpoint error: {e}'}), 500
