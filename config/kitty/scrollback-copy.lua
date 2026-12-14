vim.opt.modeline = false
vim.opt.laststatus = 2
vim.opt.statusline = " Scrollback  %= v/V/Ctrl-V Select  ·  y Copy  ·  q Close "

vim.keymap.set({ "n", "x" }, "q", "<Cmd>qa!<CR>", { silent = true })

vim.api.nvim_create_autocmd("VimEnter", {
  once = true,
  callback = function()
    vim.bo.modified = false
    vim.bo.modifiable = false
    vim.bo.readonly = true
    vim.cmd.normal({ bang = true, args = { "G" } })
  end,
})

vim.api.nvim_create_autocmd("TextYankPost", {
  callback = function()
    local yank = vim.v.event
    if yank.operator == "y" and #yank.regcontents > 0 then
      local lines = yank.regcontents
      if yank.regtype == "V" then
        lines[#lines + 1] = ""
      end
      require("vim.ui.clipboard.osc52").copy("+")(lines)
      vim.schedule(function()
        vim.cmd("qa!")
      end)
    end
  end,
})
