if vim.env.TERM ~= "xterm-kitty" or not vim.env.KITTY_WINDOW_ID or not vim.api.nvim_ui_send then
  return
end

local function set_kitty_var(name, value)
  local assignment = value and ("=" .. vim.base64.encode(value)) or ""
  vim.api.nvim_ui_send("\027]1337;SetUserVar=" .. name .. assignment .. "\007")
end

local group = vim.api.nvim_create_augroup("KittyNavigation", { clear = true })
vim.api.nvim_create_autocmd({ "UIEnter", "VimResume" }, {
  group = group,
  callback = function()
    set_kitty_var("nvim_navigation", "1")
  end,
})
vim.api.nvim_create_autocmd({ "VimLeavePre", "VimSuspend" }, {
  group = group,
  callback = function()
    set_kitty_var("nvim_navigation")
  end,
})

local directions = { h = "left", j = "bottom", k = "top", l = "right" }
for key, direction in pairs(directions) do
  vim.keymap.set("n", "<C-S-" .. key .. ">", function()
    local window = vim.api.nvim_get_current_win()
    vim.cmd.wincmd(key)
    if vim.api.nvim_get_current_win() == window then
      set_kitty_var("nvim_focus_neighbor", direction)
    end
  end, { desc = "Focus Neovim or Kitty window " .. direction })
end
