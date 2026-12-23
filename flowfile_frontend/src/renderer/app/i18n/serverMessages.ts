import i18n from "./index";

/**
 * Server-side validation messages arrive in English (FastAPI/Pydantic compose
 * them as `field: message`). They are shown verbatim in toasts, so this maps the
 * well-known phrases to the current UI language while keeping the field name —
 * an identifier — as written.
 */
const MESSAGE_MAP: Record<string, string> = {
  "Password must not be empty": "密码不能为空",
  "Password must be at least 8 characters long": "密码至少需要 8 个字符",
  "Password must contain at least one number": "密码至少要包含一个数字",
  "Password must contain at least one special character (!@#$%^&*()_+-=[]{}|;:,.<>?)":
    "密码至少要包含一个特殊字符（!@#$%^&*()_+-=[]{}|;:,.<>?）",
  "Incorrect username or password": "用户名或密码不正确",
  "User not found": "用户不存在",
  "Email already exists": "邮箱已被占用",
  "Cannot disable your own account": "不能停用自己的账号",
  "Cannot remove your own admin privileges": "不能取消自己的管理员权限",
  "Field required": "此字段为必填",
  "Input should be a valid integer": "需要是有效的整数",
  "Input should be a valid number": "需要是有效的数字",
  "Input should be a valid string": "需要是有效的文本",
  "Input should be a valid boolean": "需要是有效的布尔值",
  "Input should be a valid list": "需要是有效的列表",
  "Input should be a valid dictionary or object to extract fields from": "需要是有效的对象",
  "Input should be greater than 0": "必须大于 0",
  "Input should be greater than or equal to 0": "必须大于或等于 0",
  "Input should be less than 0": "必须小于 0",
  "Input should be less than or equal to 0": "必须小于或等于 0",
  "String should have at least 1 character": "至少需要 1 个字符",
  "none is not an allowed value": "该字段不能为空",
  "value is not a valid enumeration member": "取值不在允许的选项范围内",
};

const FIELD_MESSAGE = /^([A-Za-z_][\w.[\]]*)\s*:\s*(.+)$/;

// Messages that embed ids/paths, so they cannot live in the flat map above.
const PATTERN_MESSAGES: { re: RegExp; render: (m: RegExpMatchArray) => string }[] = [
  {
    // Password min length comes from FLOWFILE_PASSWORD_MIN_LENGTH, so any N.
    re: /^Password must be at least (\d+) characters long$/,
    render: (m) => `密码至少需要 ${m[1]} 个字符`,
  },
  {
    // A flow file is already registered in another catalog namespace.
    re: /^flow_path '(.+)' is already registered under namespace (\d+); refusing to reassign to (\d+)$/,
    render: (m) =>
      `文件“${m[1]}”已注册在命名空间 ${m[2]} 中，不能再改注册到命名空间 ${m[3]}；请在目录中打开该流程，或换一个文件名保存。`,
  },
  {
    re: /^A flow named '(.+)' already exists in this namespace\. Select it in the catalog picker to overwrite, or choose a different name\.$/,
    render: (m) =>
      `该命名空间中已存在名为“${m[1]}”的流程。请在目录选择器中选中它进行覆盖，或换一个名称。`,
  },
];

function translatePattern(trimmed: string): string | null {
  for (const { re, render } of PATTERN_MESSAGES) {
    const match = trimmed.match(re);
    if (match) return render(match);
  }
  return null;
}

function translateOne(part: string): string {
  const trimmed = part.trim();
  if (!trimmed) return trimmed;
  const match = trimmed.match(FIELD_MESSAGE);
  if (match) {
    const [, field, message] = match;
    const translated = MESSAGE_MAP[message.trim()];
    return translated ? `${field}：${translated}` : trimmed;
  }
  const direct = MESSAGE_MAP[trimmed];
  if (direct) return direct;
  return translatePattern(trimmed) ?? trimmed;
}

/** Translates the known server phrases inside a `; `-joined message. */
export function translateServerMessage(text: string): string {
  if (!text) return text;
  // Only the English catalogue needs the rewrite; the server speaks English.
  if (i18n.global.locale.value === "gb") return text;
  if (i18n.global.locale.value !== "zh") return text;
  return text.split("; ").map(translateOne).join("；");
}
