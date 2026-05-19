# Feature 03: Authentication & RBAC (Deep Specification)

Status: reference
Owner: platform engineering
Audience: engineering and product stakeholders
Last reviewed: 2026-05-19
Document class: reference


## Overview

StockAI implements a **JWT-based authentication system** with **role-based access control (RBAC)** to protect all sensitive operations. The system supports three roles — `admin`, `user`, and `read_only` — each with precisely scoped permissions. All authentication events (login, failure, token validation) are audit-logged for compliance.

---

## Architecture & Data Flow

```mermaid
graph LR
    CLIENT[Client Request] -->|Username + Password| AUTH["/api/v1/auth/token"]
    AUTH -->|Validates credentials| DB[(Users Table)]
    DB -->|User record| AUTH
    AUTH -->|Generates JWT| TOKEN["JWT Access Token"]
    TOKEN -->|Bearer header| PROTECTED[Protected Endpoints]
    PROTECTED -->|Extracts & validates| RBAC{"RBAC Check"}
    RBAC -->|Authorized| HANDLER[Request Handler]
    RBAC -->|Forbidden 403| REJECT[Reject]
    HANDLER -->|Audit log| AUDIT[(audit_logs)]
```

---

## Detailed Configuration Specifications

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | `super_secret_dev_key_for_jwt` | HMAC SHA-256 signing secret. MUST be changed in production. |
| `ALGORITHM` | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token Time-To-Live (TTL). Short TTL limits exposure of compromised tokens. |

### Role Permissions Matrix

| Endpoint / Action | `read_only` | `user` | `admin` |
|---|:---:|:---:|:---:|
| `GET /api/v1/features/*` | ✅ | ✅ | ✅ |
| `POST /api/v1/ingest/*` | ❌ | ✅ | ✅ |
| `POST /api/v1/paper/execute/*`| ❌ | ✅ | ✅ |
| `POST /api/v1/models/*/train` | ❌ | ❌ | ✅ |
| `POST /api/v1/models/*/promote`| ❌ | ❌ | ✅ |

---

## Code-Level Implementation Details

### Source File: `services/api/routers/auth.py`

```python
from datetime import datetime, timedelta
from jose import jwt, JWTError
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Generates the JWT with role claims."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=60)
        
    to_encode.update({"exp": expire})
    # data expects {"sub": username, "role": user_role}
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm="HS256")
    return encoded_jwt

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    """Dependency for extracting and validating the JWT."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None or role is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
        
    user = await get_user_by_username(db, username=username)
    if user is None or not user.is_active:
        raise credentials_exception
    return user

def require_role(allowed_roles: list[str]):
    """Closure for generating RBAC dependencies."""
    def role_checker(current_user: User = Depends(get_current_user)):
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Requires one of: {allowed_roles}"
            )
        return current_user
    return role_checker

# Example usage:
# @router.post("/promote", dependencies=[Depends(require_role(["admin"]))])
```

---

## API & Data Contracts

### Request: `POST /api/v1/auth/token`
Uses `application/x-www-form-urlencoded` standard for OAuth2 compatibility.

**Payload:**
```text
username=admin&password=mysecurepassword
```

### Response: Success
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "role": "admin",
  "expires_in": 3600
}
```

---

## UI / UX Design Specifications

### Login Screen Flow

1. **Initial State:** User is presented with a centralized login modal (`#loginModal`). Background is heavily blurred `backdrop-filter: blur(20px)`.
2. **Interaction:** User inputs credentials and hits "Login".
3. **Loading State:** The login button text changes to a spinner SVG, and the button is disabled to prevent double submission.
4. **Error Handling (401):** If credentials fail, the input fields gain a red border (`--bearish-red: #ef4444`) and shake slightly using a CSS keyframe animation (`animation: shake 0.4s ease`). A toast notification displays "Invalid username or password."
5. **Success (200):** Token is saved to `sessionStorage` (preventing persistent cross-tab hijacking vs `localStorage`). The modal fades out (`opacity: 0; transition: opacity 0.3s`), and `switchView('dashboard')` is triggered.

### Token Expiry Handling

If a background API call returns `401 Unauthorized`:
1. The UI immediately halts the current action.
2. `sessionStorage.removeItem('access_token')` is called.
3. The `#loginModal` is re-rendered over the current view with a toast: "Session expired. Please log in again."

---

## Continuous Improvement & Future Roadmap

### Technical Debt & Optimization

1. **Token Refresh Mechanism:** Currently, users must re-enter passwords every 60 minutes. **Improvement:** Implement a `/auth/refresh` endpoint using a long-lived HTTP-only, Secure cookie containing a `refresh_token`. The frontend can silently refresh the short-lived JWT in the background.
2. **Brute Force Protection:** **Improvement:** Implement rate-limiting via Redis on the `/auth/token` endpoint (e.g., max 5 attempts per IP per 10 minutes) to prevent password guessing.

### UI/UX Roadmap

1. **Role-Based UI Toggles:** Currently, the UI might show an "Execute Trade" button to a `read_only` user, only to fail with a 403 when clicked. **Improvement:** Read the `role` from the JWT payload payload upon login and actively hide/disable DOM elements (buttons, forms) that the user does not have permission to use.
